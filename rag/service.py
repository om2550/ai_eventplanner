"""Unified RAG service orchestrating document ingestion, directory scanning, and event context retrieval."""
import logging
import os
import re
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from langchain_core.embeddings import Embeddings

from rag.config import (
    CHROMA_PERSIST_DIRECTORY,
    CHROMA_COLLECTION_NAME,
    SUPPORTED_CATEGORIES,
    RAG_DOCUMENTS_DIR,
    MIME_TYPE_MAPPING,
)
from rag.loader import (
    load_document_bytes,
    load_document_file,
    _sanitize_filename,
    _generate_doc_id,
)
from rag.retriever import search_knowledge_base, format_retrieved_context
from rag.vectorstore import (
    get_chroma_client,
    add_documents_to_vectorstore,
    delete_document_by_id,
    list_ingested_documents,
    get_collection_stats,
    reset_collection,
)

logger = logging.getLogger(__name__)


def _validate_doc_id(doc_id: str) -> str:
    """Strictly validate document ID to block path traversal and wildcard glob characters."""
    if not doc_id or not isinstance(doc_id, str):
        raise ValueError("Invalid document identifier.")
    cleaned = doc_id.strip()
    if (
        not cleaned
        or cleaned.startswith(".")
        or ".." in cleaned
        or "/" in cleaned
        or "\\" in cleaned
        or any(ch in cleaned for ch in ("*", "?", "[", "]", "\x00"))
        or not re.fullmatch(r"[A-Za-z0-9._-]+", cleaned)
    ):
        raise ValueError("Invalid document identifier.")
    return cleaned


def _is_safe_path(path: Path, allowed_dirs: Optional[List[Path]] = None) -> bool:
    """Validate that the path resolves strictly within authorized application storage directories."""
    try:
        import tempfile
        resolved = path.resolve()
        allowed_roots = [
            RAG_DOCUMENTS_DIR.resolve(),
            Path("knowledge_base").resolve(),
            Path("data").resolve(),
            Path(tempfile.gettempdir()).resolve(),
        ]
        if allowed_dirs:
            for d in allowed_dirs:
                if d:
                    allowed_roots.append(Path(d).resolve())
        return any(
            resolved.is_relative_to(root)
            for root in allowed_roots
        )
    except Exception:
        return False


class RagService:
    """Service layer coordinating knowledge base ingestion, semantic querying, and prompt grounding."""

    def __init__(
        self,
        persist_directory: Optional[str] = None,
        collection_name: Optional[str] = None,
        embedding_function: Optional[Embeddings] = None,
        documents_dir: Optional[Path] = None,
    ):
        self.persist_directory = persist_directory or CHROMA_PERSIST_DIRECTORY
        self.collection_name = collection_name or CHROMA_COLLECTION_NAME
        self.embedding_function = embedding_function
        self.documents_dir = documents_dir or RAG_DOCUMENTS_DIR
        self.documents_dir.mkdir(parents=True, exist_ok=True)

    def save_raw_document(self, content: bytes, filename: str, doc_id: str) -> Path:
        """Persist raw document bytes to dedicated local storage data/rag_documents/."""
        safe_name = _sanitize_filename(filename)
        ext = Path(safe_name).suffix.lower()
        storage_filename = f"{doc_id}_{safe_name}"
        target_path = self.documents_dir / storage_filename
        target_path.write_bytes(content)
        logger.info("Saved original document (%d bytes) to %s", len(content), target_path)
        return target_path

    def ingest_bytes(
        self,
        content: bytes,
        filename: str,
        category: Optional[str] = None,
        overwrite: bool = False,
    ) -> Dict[str, Any]:
        """Ingest raw document bytes (e.g. from FastAPI file upload)."""
        safe_name = _sanitize_filename(filename)
        doc_id = _generate_doc_id(content, safe_name)

        # Persist raw document file first for persistent viewing and downloads
        saved_file_path = self.save_raw_document(content=content, filename=safe_name, doc_id=doc_id)
        rel_storage_path = str(saved_file_path.relative_to(Path.cwd())) if saved_file_path.is_relative_to(Path.cwd()) else str(saved_file_path)

        chunks = load_document_bytes(
            content=content,
            filename=safe_name,
            category=category,
            storage_path=rel_storage_path,
        )
        if not chunks:
            return {"status": "skipped", "message": "No valid text chunks extracted.", "chunks_inserted": 0}

        ext = Path(safe_name).suffix.lower().lstrip(".")
        file_type = "md" if ext == "markdown" else (ext or "txt")

        inserted, skipped = add_documents_to_vectorstore(
            documents=chunks,
            persist_directory=self.persist_directory,
            collection_name=self.collection_name,
            embedding_function=self.embedding_function,
            overwrite=overwrite,
        )

        return {
            "status": "success" if inserted > 0 else "skipped",
            "doc_id": doc_id,
            "filename": safe_name,
            "file_type": file_type,
            "category": chunks[0].metadata.get("category"),
            "chunks_inserted": inserted,
            "docs_skipped": skipped,
            "storage_path": rel_storage_path,
        }

    def ingest_file(
        self,
        file_path: str,
        category: Optional[str] = None,
        overwrite: bool = False,
    ) -> Dict[str, Any]:
        """Ingest a single document file from disk into the vectorstore and sync to rag_documents."""
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"Knowledge document not found at: {file_path}")

        content = path.read_bytes()
        return self.ingest_bytes(
            content=content,
            filename=path.name,
            category=category,
            overwrite=overwrite,
        )

    def ingest_text(
        self,
        text: str,
        title: str,
        category: str,
        overwrite: bool = False,
    ) -> Dict[str, Any]:
        """Ingest plain text snippet as a document into the knowledge base."""
        filename = f"{title.lower().replace(' ', '_')}.txt"
        return self.ingest_bytes(
            content=text.encode("utf-8"),
            filename=filename,
            category=category,
            overwrite=overwrite,
        )

    def seed_knowledge_base_directory(
        self,
        directory: str = "knowledge_base",
        overwrite: bool = False,
    ) -> Dict[str, Any]:
        """Scan knowledge_base directory, persist files in data/rag_documents, and ingest all sample documents."""
        base_path = Path(directory)
        if not base_path.exists():
            return {"status": "error", "message": f"Directory not found: {directory}", "files_ingested": 0}

        ingested_files: List[Dict[str, Any]] = []
        total_chunks = 0

        # Scan for supported file extensions (.txt, .md, .pdf, .docx)
        for ext in ("*.txt", "*.md", "*.pdf", "*.docx"):
            for file_path in base_path.rglob(ext):
                parent_category = file_path.parent.name
                category = parent_category if parent_category in SUPPORTED_CATEGORIES else "event_planning"
                try:
                    res = self.ingest_file(str(file_path), category=category, overwrite=overwrite)
                    if res.get("status") == "success":
                        ingested_files.append(res)
                        total_chunks += res.get("chunks_inserted", 0)
                except Exception as exc:
                    logger.warning("Failed ingesting %s: %s", file_path, exc)

        return {
            "status": "success",
            "directory": str(base_path),
            "files_ingested": len(ingested_files),
            "total_chunks_inserted": total_chunks,
            "details": ingested_files,
        }

    def search(
        self,
        query: str,
        category: Optional[str] = None,
        top_k: int = 3,
        score_threshold: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """Search knowledge base with semantic similarity and optional category filter."""
        return search_knowledge_base(
            query=query,
            category=category,
            top_k=top_k,
            score_threshold=score_threshold,
            persist_directory=self.persist_directory,
            collection_name=self.collection_name,
            embedding_function=self.embedding_function,
        )

    def retrieve_context_for_event(
        self,
        event: Dict[str, Any],
        top_k_per_query: int = 3,
        max_total_chunks: int = 14,
    ) -> Dict[str, Any]:
        """Perform targeted multi-angle semantic retrieval for event plan grounding with diversity enforcement."""
        event_type = event.get("type", "Event")
        guests = event.get("guests", 50)
        budget = event.get("budget", 100000.0)
        cuisine = event.get("cuisine", "")
        theme = event.get("theme", "")
        location = event.get("location", "")
        venue_type = event.get("venue_type", "Indoor")
        dietary = event.get("dietary", "")

        # 6-angle targeted queries across all domain categories
        queries = [
            (f"{event_type} event planning principles, space requirements, capacity planning, and timeline for {guests} guests in {location}", "event_planning"),
            (f"{venue_type} venue selection criteria, acoustics, electrical infrastructure, parking, and accessibility", "venue_information"),
            (f"catering service styles, food portions per guest, vegetarian vegan Jain options, and dietary allergen protocols for {cuisine or event_type} {dietary}", "catering"),
            (f"{theme or event_type} decoration, floral design, color palettes, stage backdrop, and lighting styling", "decoration"),
            (f"budget allocation percentages, contingency reserves, and cost saving strategies for budget {budget}", "budgeting"),
            (f"{event_type} master timeline benchmarks, vendor coordination, and execution countdown checklist", "event_checklists"),
        ]

        retrieved_chunks: List[Dict[str, Any]] = []
        seen_chunk_ids = set()
        seen_doc_counts: Dict[str, int] = {}

        for query_str, cat in queries:
            results = self.search(query=query_str, category=cat, top_k=top_k_per_query)
            for chunk in results:
                cid = chunk.get("chunk_id")
                did = chunk.get("doc_id") or chunk.get("filename") or "doc"
                if cid and cid not in seen_chunk_ids:
                    # Enforce document diversity: max 3 chunks from any single document
                    if seen_doc_counts.get(did, 0) < 3:
                        seen_chunk_ids.add(cid)
                        seen_doc_counts[did] = seen_doc_counts.get(did, 0) + 1
                        retrieved_chunks.append(chunk)

        retrieved_chunks.sort(key=lambda x: x.get("score", 0.0), reverse=True)
        # Target 8–14 relevant chunks across diverse domain documents
        top_chunks = retrieved_chunks[:max_total_chunks]

        has_knowledge = len(top_chunks) > 0
        context_text = format_retrieved_context(top_chunks)

        sources = []
        categories_found = []
        for c in top_chunks:
            source_label = c.get("source") or c.get("filename")
            if source_label and source_label not in sources:
                sources.append(source_label)
            cat_label = c.get("category")
            if cat_label and cat_label not in categories_found:
                categories_found.append(cat_label)

        return {
            "has_knowledge": has_knowledge,
            "context_text": context_text,
            "sources": sources,
            "categories": categories_found,
            "chunks_count": len(top_chunks),
            "chunks": top_chunks,
            "queries_used": [q[0] for q in queries],
        }

    def list_documents(self) -> List[Dict[str, Any]]:
        """List all ingested documents in the vectorstore with file type and status."""
        return list_ingested_documents(
            persist_directory=self.persist_directory,
            collection_name=self.collection_name,
        )

    def delete_document(self, doc_id: str) -> Dict[str, Any]:
        """Delete document chunks by validated document ID and remove matching raw file."""
        clean_doc_id = _validate_doc_id(doc_id)
        deleted = delete_document_by_id(
            doc_id=clean_doc_id,
            persist_directory=self.persist_directory,
            collection_name=self.collection_name,
        )
        # Safely clean up stored raw file without wildcard globbing
        if self.documents_dir.is_dir():
            for entry in self.documents_dir.iterdir():
                if not entry.is_file():
                    continue
                if entry.name == clean_doc_id or entry.name.startswith(f"{clean_doc_id}_"):
                    if _is_safe_path(entry, allowed_dirs=[self.documents_dir]):
                        try:
                            entry.unlink()
                        except Exception as exc:
                            logger.warning("Could not delete raw file %s: %s", entry, exc)

        return {
            "status": "success" if deleted > 0 else "not_found",
            "doc_id": clean_doc_id,
            "chunks_deleted": deleted,
        }

    def get_document_file(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Locate raw file on disk for a given doc_id with path traversal defense.

        Checks data/rag_documents/ and falls back to knowledge_base/ if needed.
        """
        doc_id = _validate_doc_id(doc_id)

        target_file: Optional[Path] = None

        # 1. Search in data/rag_documents/ for exact or doc_id prefix matches safely
        if self.documents_dir.is_dir():
            candidates = sorted(
                entry for entry in self.documents_dir.iterdir()
                if entry.is_file() and (entry.name == doc_id or entry.name.startswith(f"{doc_id}_") or entry.name.startswith(doc_id))
            )
            if candidates:
                target_file = candidates[0]

        # 2. If not found in rag_documents, inspect ChromaDB metadata for original filename
        if not target_file:
            try:
                client = get_chroma_client(self.persist_directory)
                col = client.get_collection(name=self.collection_name)
                res = col.get(where={"doc_id": doc_id}, include=["metadatas"])
                metas = res.get("metadatas") or []
                if metas and metas[0]:
                    fn = metas[0].get("filename")
                    sp = metas[0].get("storage_path")
                    if sp and Path(sp).is_file():
                        target_file = Path(sp)
                    elif fn:
                        # Search in knowledge_base
                        kb_candidates = list(Path("knowledge_base").rglob(fn))
                        if kb_candidates:
                            target_file = kb_candidates[0]
            except Exception as exc:
                logger.warning("Error searching Chroma metadata for doc_id %s: %s", doc_id, exc)

        # 3. Fallback: fuzzy stem match in knowledge_base
        if not target_file:
            stem = doc_id.split("_")[0] if "_" in doc_id else doc_id
            kb_matches = list(Path("knowledge_base").rglob(f"*{stem}*"))
            if kb_matches:
                target_file = kb_matches[0]

        if not target_file or not target_file.is_file():
            return None

        # Security check: ensure path is within authorized directories
        if not _is_safe_path(target_file, allowed_dirs=[self.documents_dir]):
            raise PermissionError("Access outside designated document storage is prohibited.")

        ext = target_file.suffix.lower()
        media_type = MIME_TYPE_MAPPING.get(ext, "application/octet-stream")

        # Determine original user filename by stripping doc_id prefix if present
        name = target_file.name
        if name.startswith(f"{doc_id}_"):
            original_filename = name[len(f"{doc_id}_"):]
        else:
            original_filename = name

        return {
            "path": str(target_file.resolve()),
            "filename": original_filename,
            "media_type": media_type,
            "file_size": target_file.stat().st_size,
            "file_type": ext.lstrip("."),
        }

    def get_document_content(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve complete reconstructed text and metadata for a document from ChromaDB."""
        doc_id = _validate_doc_id(doc_id)

        try:
            client = get_chroma_client(self.persist_directory)
            col = client.get_collection(name=self.collection_name)
            # Query all chunks with this doc_id
            records = col.get(where={"doc_id": doc_id}, include=["documents", "metadatas"])
        except Exception as exc:
            logger.warning("Failed querying Chroma for doc_id %s: %s", doc_id, exc)
            return None

        docs = records.get("documents") or []
        metas = records.get("metadatas") or []

        if not docs:
            # Fallback search by matching doc_id in all metadata if exact where was empty
            try:
                all_rec = col.get(include=["documents", "metadatas"])
                matched_docs = []
                matched_metas = []
                for d, m in zip(all_rec.get("documents") or [], all_rec.get("metadatas") or []):
                    if m and m.get("doc_id") == doc_id:
                        matched_docs.append(d)
                        matched_metas.append(m)
                docs, metas = matched_docs, matched_metas
            except Exception:
                pass

        if not docs:
            return None

        # Sort chunks by chunk_index or page
        chunk_items = []
        for d, m in zip(docs, metas):
            m = m or {}
            chunk_items.append({
                "chunk_id": m.get("chunk_id"),
                "chunk_index": m.get("chunk_index", 0),
                "page": m.get("page"),
                "content": d,
            })

        chunk_items.sort(key=lambda x: (x.get("page") or 1, x.get("chunk_index") or 0))

        first_meta = metas[0] if metas else {}
        filename = first_meta.get("filename", "document.txt")
        category = first_meta.get("category", "event_planning")
        upload_date = first_meta.get("upload_date")
        ext = Path(filename).suffix.lower().lstrip(".")
        file_type = first_meta.get("file_type") or ("md" if ext == "markdown" else (ext or "txt"))

        reconstructed_text = "\n\n".join(item["content"] for item in chunk_items)

        # Check raw file availability for verbatim content
        raw_info = self.get_document_file(doc_id)
        if raw_info and raw_info.get("path"):
            try:
                raw_path = Path(raw_info["path"])
                if raw_path.is_file() and raw_path.suffix.lower() in [".txt", ".md"]:
                    raw_text = raw_path.read_text(encoding="utf-8", errors="replace")
                    if raw_text.strip():
                        reconstructed_text = raw_text
            except Exception as read_exc:
                logger.debug("Failed reading direct raw text for %s: %s", doc_id, read_exc)

        return {
            "doc_id": doc_id,
            "filename": filename,
            "category": category,
            "file_type": file_type,
            "upload_date": upload_date,
            "total_chunks": len(chunk_items),
            "extracted_text": reconstructed_text,
            "has_raw_file": raw_info is not None,
            "file_size": raw_info["file_size"] if raw_info else len(reconstructed_text.encode("utf-8")),
            "chunks": chunk_items,
        }

    def get_status(self) -> Dict[str, Any]:
        """Return collection and persistence status."""
        return get_collection_stats(
            persist_directory=self.persist_directory,
            collection_name=self.collection_name,
        )

    def rebuild_collection(self) -> None:
        """Wipe collection and re-seed from knowledge_base directory."""
        reset_collection(
            persist_directory=self.persist_directory,
            collection_name=self.collection_name,
        )
        self.seed_knowledge_base_directory(overwrite=True)


# Default singleton instance
default_rag_service = RagService()
