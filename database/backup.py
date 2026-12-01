"""WAL-safe SQLite backup and verified recovery utilities.

Uses sqlite3.Connection.backup() so hot backups remain transactionally consistent
even when SQLite runs in WAL journal mode. Never mutates or overwrites existing
database records during backup creation.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import sqlite3
import sys
from typing import Any, Optional

from config import BACKUP_DIR, PROJECT_ROOT


def resolve_sqlite_db_path(database_url: Optional[str] = None) -> Path:
    """Resolve a SQLAlchemy/SQLite URL or file path to an absolute filesystem Path."""
    raw = (database_url or os.getenv("DATABASE_URL") or "").strip()
    if not raw:
        from database.session import DATABASE_URL

        raw = DATABASE_URL

    if raw.startswith("sqlite:///"):
        raw_path = raw[len("sqlite:///"):]
    elif raw.startswith("sqlite://"):
        raw_path = raw[len("sqlite://"):]
    else:
        raw_path = raw

    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = PROJECT_ROOT / candidate
    return candidate.resolve()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _restrict_permissions(path: Path, mode: int) -> None:
    try:
        os.chmod(path, mode)
    except OSError:
        # Windows ACLs do not map directly to POSIX mode bits; keep silent fallback.
        pass


def verify_sqlite_integrity(db_path: Path) -> dict[str, Any]:
    """Run PRAGMA integrity_check and return basic table row counts."""
    if not db_path.exists() or not db_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")

    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True, timeout=15.0)
    try:
        integrity_rows = conn.execute("PRAGMA integrity_check;").fetchall()
        integrity_result = integrity_rows[0][0] if integrity_rows else "unknown"
        if integrity_result != "ok":
            raise RuntimeError(f"SQLite integrity check failed for {db_path.name}: {integrity_result}")

        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
            ).fetchall()
        ]
        table_counts: dict[str, int] = {}
        for table in tables:
            safe_table = table.replace('"', '""')
            count_row = conn.execute(f'SELECT COUNT(*) FROM "{safe_table}";').fetchone()
            table_counts[table] = int(count_row[0]) if count_row else 0

        journal_row = conn.execute("PRAGMA journal_mode;").fetchone()
        return {
            "integrity": integrity_result,
            "journal_mode": str(journal_row[0]).lower() if journal_row else "unknown",
            "table_counts": table_counts,
        }
    finally:
        conn.close()


def create_sqlite_backup(
    db_path: Optional[str | Path] = None,
    backup_dir: Optional[str | Path] = None,
    *,
    label: str = "manual",
) -> dict[str, Any]:
    """Create a hot, WAL-consistent SQLite backup with SHA-256 digest and integrity verification."""
    source_path = Path(db_path).resolve() if db_path is not None else resolve_sqlite_db_path()
    if not source_path.exists() or not source_path.is_file():
        raise FileNotFoundError(f"Source SQLite database does not exist: {source_path}")

    target_dir = Path(backup_dir or BACKUP_DIR).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    _restrict_permissions(target_dir, 0o700)

    safe_label = "".join(ch if ch.isalnum() or ch in ("-", "_") else "-" for ch in (label or "manual")).strip("-") or "manual"
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    final_backup_path = target_dir / f"{source_path.stem}_{safe_label}_{timestamp}.db"
    staging_path = target_dir / f".{final_backup_path.name}.tmp"

    if staging_path.exists():
        staging_path.unlink()

    src_conn = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True, timeout=30.0)
    dst_conn = sqlite3.connect(str(staging_path), timeout=30.0)
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
    except Exception:
        dst_conn.close()
        src_conn.close()
        if staging_path.exists():
            staging_path.unlink()
        raise
    else:
        dst_conn.close()
        src_conn.close()

    try:
        verification = verify_sqlite_integrity(staging_path)
    except Exception:
        if staging_path.exists():
            staging_path.unlink()
        raise

    os.replace(staging_path, final_backup_path)
    _restrict_permissions(final_backup_path, 0o600)

    digest = _sha256_file(final_backup_path)
    checksum_path = Path(f"{final_backup_path}.sha256")
    checksum_path.write_text(f"{digest}  {final_backup_path.name}\n", encoding="utf-8")
    _restrict_permissions(checksum_path, 0o600)

    return {
        "source_path": str(source_path),
        "backup_path": str(final_backup_path),
        "sha256_path": str(checksum_path),
        "sha256": digest,
        "size_bytes": final_backup_path.stat().st_size,
        "integrity": verification["integrity"],
        "table_counts": verification["table_counts"],
    }


def restore_sqlite_backup(
    backup_path: str | Path,
    target_db_path: Optional[str | Path] = None,
    *,
    verify_checksum: bool = True,
    create_safety_copy: bool = True,
) -> dict[str, Any]:
    """Restore a verified SQLite backup onto a target database path (stop services first)."""
    src_backup = Path(backup_path).resolve()
    if not src_backup.exists() or not src_backup.is_file():
        raise FileNotFoundError(f"Backup file does not exist: {src_backup}")

    checksum_path = Path(f"{src_backup}.sha256")
    if verify_checksum and checksum_path.exists():
        expected = checksum_path.read_text(encoding="utf-8").strip().split()[0].lower()
        actual = _sha256_file(src_backup).lower()
        if actual != expected:
            raise ValueError(f"Backup checksum mismatch for {src_backup.name}")

    backup_info = verify_sqlite_integrity(src_backup)

    destination = Path(target_db_path).resolve() if target_db_path is not None else resolve_sqlite_db_path()
    destination.parent.mkdir(parents=True, exist_ok=True)

    safety_backup: Optional[dict[str, Any]] = None
    if create_safety_copy and destination.exists():
        safety_backup = create_sqlite_backup(
            db_path=destination,
            backup_dir=src_backup.parent,
            label="pre-restore-safety",
        )

    staging_restore = destination.parent / f".{destination.name}.restore.tmp"
    if staging_restore.exists():
        staging_restore.unlink()

    src_conn = sqlite3.connect(f"file:{src_backup.as_posix()}?mode=ro", uri=True, timeout=30.0)
    dst_conn = sqlite3.connect(str(staging_restore), timeout=30.0)
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
    except Exception:
        dst_conn.close()
        src_conn.close()
        if staging_restore.exists():
            staging_restore.unlink()
        raise
    else:
        dst_conn.close()
        src_conn.close()

    # Remove stale WAL/SHM sidecars for the offline target before atomic swap.
    for suffix in ("-wal", "-shm"):
        sidecar = Path(f"{destination}{suffix}")
        if sidecar.exists():
            sidecar.unlink()

    os.replace(staging_restore, destination)
    restored_info = verify_sqlite_integrity(destination)

    return {
        "restored_from": str(src_backup),
        "target_path": str(destination),
        "safety_backup_path": safety_backup["backup_path"] if safety_backup else None,
        "integrity": restored_info["integrity"],
        "table_counts": restored_info["table_counts"] or backup_info["table_counts"],
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="WAL-safe SQLite backup and recovery tool.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    backup_cmd = subparsers.add_parser("backup", help="Create a consistent WAL-safe SQLite backup.")
    backup_cmd.add_argument("--db", help="Source SQLite file path (defaults to DATABASE_URL).")
    backup_cmd.add_argument("--out", help="Destination backup directory (defaults to BACKUP_DIR).")
    backup_cmd.add_argument("--label", default="manual", help="Backup filename label.")

    verify_cmd = subparsers.add_parser("verify", help="Verify backup integrity and SHA-256 checksum.")
    verify_cmd.add_argument("backup_file", help="Path to the .db backup file.")

    restore_cmd = subparsers.add_parser("restore", help="Restore a verified backup into target DB (stop backend first).")
    restore_cmd.add_argument("backup_file", help="Path to the .db backup file.")
    restore_cmd.add_argument("--target", help="Target SQLite file path (defaults to DATABASE_URL).")
    restore_cmd.add_argument("--yes", action="store_true", required=True, help="Confirm replacing the offline target DB.")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "backup":
        result = create_sqlite_backup(db_path=args.db, backup_dir=args.out, label=args.label)
        print(f"Backup created: {result['backup_path']} ({result['size_bytes']} bytes, sha256={result['sha256']})")
        return 0
    if args.command == "verify":
        target = Path(args.backup_file).resolve()
        checksum_path = Path(f"{target}.sha256")
        if checksum_path.exists():
            expected = checksum_path.read_text(encoding="utf-8").strip().split()[0].lower()
            actual = _sha256_file(target).lower()
            if actual != expected:
                print(f"Checksum mismatch for {target}", file=sys.stderr)
                return 1
        info = verify_sqlite_integrity(target)
        print(f"Verified OK: {target} (tables={info['table_counts']})")
        return 0
    if args.command == "restore":
        result = restore_sqlite_backup(args.backup_file, target_db_path=args.target)
        print(f"Restored OK to {result['target_path']} (safety_copy={result['safety_backup_path']})")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
