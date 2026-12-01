"""Text cleaning and chunking using RecursiveCharacterTextSplitter."""
import re
from typing import Dict, Any, List
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag.config import DEFAULT_CHUNK_SIZE, DEFAULT_CHUNK_OVERLAP


def clean_text(text: str) -> str:
    """Normalize text whitespace, strip null bytes, and standardize line breaks."""
    if not text:
        return ""
    # Remove null bytes
    cleaned = text.replace("\x00", "")
    # Normalize carriage returns
    cleaned = re.sub(r"\r\n?", "\n", cleaned)
    # Collapse multiple consecutive blank lines to double newline
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    # Strip leading/trailing whitespace
    return cleaned.strip()


def split_text_into_chunks(
    text: str,
    metadata: Dict[str, Any],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> List[Document]:
    """Split text into overlapping Document chunks using RecursiveCharacterTextSplitter.

    Each chunk inherits document metadata and receives a deterministic chunk_id and index.
    """
    cleaned = clean_text(text)
    if not cleaned:
        return []

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    raw_chunks = splitter.split_text(cleaned)
    doc_id = metadata.get("doc_id", "doc")
    total_chunks = len(raw_chunks)

    documents: List[Document] = []
    for idx, chunk in enumerate(raw_chunks):
        chunk_meta = dict(metadata)
        chunk_meta["chunk_index"] = idx
        chunk_meta["total_chunks"] = total_chunks
        chunk_meta["chunk_id"] = f"{doc_id}_chunk_{idx}"
        documents.append(Document(page_content=chunk, metadata=chunk_meta))

    return documents
