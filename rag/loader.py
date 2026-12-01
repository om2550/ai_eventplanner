"""Document loaders for TXT, Markdown, PDF, and DOCX formats."""
import hashlib
import io
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional
import pypdf
from langchain_core.documents import Document

from rag.config import SUPPORTED_CATEGORIES, SUPPORTED_EXTENSIONS
from rag.splitter import split_text_into_chunks


def _sanitize_filename(filename: str) -> str:
    """Sanitize filename to prevent path traversal attacks, extracting only the safe basename."""
    # Strip directory separators and path traversal patterns
    raw_base = os.path.basename(filename.replace("\\", "/"))
    # Clean hidden dots or special characters
    clean = Path(raw_base).name.lstrip(".")
    return clean if clean else "document.txt"


def _generate_doc_id(content_bytes: bytes, filename: str) -> str:
    """Generate a stable, deterministic document ID using SHA-256 digest."""
    sha = hashlib.sha256(content_bytes).hexdigest()[:16]
    sanitized_name = Path(filename).stem.replace(" ", "_").lower()
    return f"{sanitized_name}_{sha}"


def _sanitize_category(category: Optional[str], default_path: Optional[str] = None) -> str:
    """Validate and normalize document category against supported categories."""
    if category and category.strip() in SUPPORTED_CATEGORIES:
        return category.strip()

    if default_path:
        parent_name = Path(default_path).parent.name.lower()
        if parent_name in SUPPORTED_CATEGORIES:
            return parent_name

    return "event_planning"


def load_document_bytes(
    content: bytes,
    filename: str,
    category: Optional[str] = None,
    chunk_size: Optional[int] = None,
    chunk_overlap: Optional[int] = None,
    storage_path: Optional[str] = None,
) -> List[Document]:
    """Parse document bytes (TXT, MD, PDF, DOCX) and return chunked Document objects with rich metadata."""
    if not content:
        return []

    safe_filename = _sanitize_filename(filename)
    ext = Path(safe_filename).suffix.lower()

    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file format '{ext}'. Supported formats: {', '.join(SUPPORTED_EXTENSIONS)}"
        )

    file_type = ext.lstrip(".")
    if file_type == "markdown":
        file_type = "md"

    doc_id = _generate_doc_id(content, safe_filename)
    safe_category = _sanitize_category(category)
    now_iso = datetime.now(timezone.utc).isoformat()

    base_metadata: Dict[str, Any] = {
        "doc_id": doc_id,
        "filename": safe_filename,
        "file_type": file_type,
        "category": safe_category,
        "source": safe_filename,
        "upload_date": now_iso,
    }
    if storage_path:
        base_metadata["storage_path"] = storage_path

    chunks: List[Document] = []

    if ext in [".txt", ".md", ".markdown"]:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            text = content.decode("latin-1", errors="replace")

        kwargs: Dict[str, Any] = {}
        if chunk_size:
            kwargs["chunk_size"] = chunk_size
        if chunk_overlap:
            kwargs["chunk_overlap"] = chunk_overlap

        chunks = split_text_into_chunks(text, base_metadata, **kwargs)

    elif ext == ".pdf":
        try:
            pdf_stream = io.BytesIO(content)
            reader = pypdf.PdfReader(pdf_stream)
            for page_num, page in enumerate(reader.pages, start=1):
                page_text = page.extract_text() or ""
                if not page_text.strip():
                    continue
                page_meta = dict(base_metadata)
                page_meta["page"] = page_num
                # Retain parent doc_id for grouping while identifying page in metadata
                kwargs = {}
                if chunk_size:
                    kwargs["chunk_size"] = chunk_size
                if chunk_overlap:
                    kwargs["chunk_overlap"] = chunk_overlap
                page_chunks = split_text_into_chunks(page_text, page_meta, **kwargs)
                chunks.extend(page_chunks)
        except Exception as exc:
            raise ValueError(f"Invalid or corrupted PDF document: {exc}") from exc

    elif ext == ".docx":
        try:
            import docx
            doc = docx.Document(io.BytesIO(content))
            paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            table_lines = []
            for table in doc.tables:
                for row in table.rows:
                    row_str = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                    if row_str:
                        table_lines.append(row_str)

            combined_text = "\n\n".join(paragraphs + table_lines).strip()
            if not combined_text:
                return []

            kwargs = {}
            if chunk_size:
                kwargs["chunk_size"] = chunk_size
            if chunk_overlap:
                kwargs["chunk_overlap"] = chunk_overlap
            chunks = split_text_into_chunks(combined_text, base_metadata, **kwargs)
        except Exception as exc:
            raise ValueError(f"Invalid or corrupted DOCX document: {exc}") from exc

    # Assign deterministic chunk IDs and sequence tracking
    total = len(chunks)
    for idx, chunk in enumerate(chunks):
        chunk.metadata["chunk_index"] = idx
        chunk.metadata["total_chunks"] = total
        chunk.metadata["doc_id"] = doc_id
        chunk.metadata["filename"] = safe_filename
        chunk.metadata["file_type"] = file_type
        page_suffix = f"_p{chunk.metadata['page']}" if "page" in chunk.metadata else ""
        chunk.metadata["chunk_id"] = f"{doc_id}{page_suffix}_c{idx}"

    return chunks


def load_document_file(
    file_path: str,
    category: Optional[str] = None,
    chunk_size: Optional[int] = None,
    chunk_overlap: Optional[int] = None,
) -> List[Document]:
    """Load and chunk a local document file by path."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Knowledge document not found at: {file_path}")

    filename = path.name
    content = path.read_bytes()
    inferred_category = _sanitize_category(category, default_path=str(path))

    return load_document_bytes(
        content=content,
        filename=filename,
        category=inferred_category,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        storage_path=str(path),
    )
