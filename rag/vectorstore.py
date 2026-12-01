"""Centralized ChromaDB persistent vector database management and deduplication."""
import logging
import os
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import chromadb
from chromadb.api import ClientAPI
from chromadb.api.models.Collection import Collection
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from rag.config import (
    CHROMA_PERSIST_DIRECTORY,
    CHROMA_MOCK_PERSIST_DIRECTORY,
    CHROMA_COLLECTION_NAME,
    GEMINI_EMBEDDING_MODEL,
    MOCK_EMBEDDING_MODEL_NAME,
    EMBEDDING_DIMENSION,
)
from rag.embeddings import get_embedding_function, is_embedding_mock

logger = logging.getLogger(__name__)


def get_chroma_client(persist_directory: Optional[str] = None, is_mock: bool = False) -> ClientAPI:
    """Instantiate a persistent ChromaDB client pointing to the configured storage path.

    Automatically routes mock embeddings to CHROMA_MOCK_PERSIST_DIRECTORY unless an explicit path is passed,
    guaranteeing production vectors and mock vectors are strictly stored in separated directories.
    """
    if persist_directory:
        target_dir = persist_directory
    elif is_mock:
        target_dir = CHROMA_MOCK_PERSIST_DIRECTORY
    else:
        target_dir = CHROMA_PERSIST_DIRECTORY

    Path(target_dir).mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=target_dir)


def get_or_create_collection(
    client: ClientAPI,
    collection_name: Optional[str] = None,
    embedding_model: Optional[str] = None,
    dimension: Optional[int] = None,
    is_mock: bool = False,
) -> Collection:
    """Retrieve or create the Chroma collection, strictly enforcing embedding model and mock/real isolation.

    If an existing collection was created with a different embedding model or a different mock flag,
    raises ValueError to prevent dimensional and semantic corruption, requiring a deliberate rebuild.
    """
    name = collection_name or CHROMA_COLLECTION_NAME
    default_model = MOCK_EMBEDDING_MODEL_NAME if is_mock else GEMINI_EMBEDDING_MODEL
    target_model = embedding_model or default_model
    target_dim = dimension or EMBEDDING_DIMENSION

    # Inspect existing collection metadata if collection already exists
    try:
        col = client.get_collection(name=name)
        existing_meta = col.metadata or {}
        existing_model = existing_meta.get("embedding_model")
        existing_is_mock = existing_meta.get("is_mock", False)

        # Enforce strict isolation: mock and production embeddings must never share a collection
        if "is_mock" in existing_meta and bool(existing_is_mock) != bool(is_mock):
            raise ValueError(
                f"Collection '{name}' embedding type conflict: collection was initialized with is_mock={existing_is_mock}, "
                f"but access was attempted with is_mock={is_mock}. Deterministic mock and live Gemini embeddings must never be mixed."
            )

        if existing_model and existing_model != target_model:
            raise ValueError(
                f"Collection '{name}' was built with embedding model '{existing_model}' "
                f"(dim: {existing_meta.get('dimension')}), but current configuration is '{target_model}' "
                f"(dim: {target_dim}). A deliberate collection rebuild and document re-embedding is required."
            )
        return col
    except (chromadb.errors.NotFoundError, Exception) as exc:
        if isinstance(exc, ValueError):
            raise
        # Collection does not exist yet; create it with metadata
        logger.info(
            "Creating new Chroma collection '%s' with embedding model '%s' (is_mock=%s)",
            name, target_model, is_mock
        )
        return client.create_collection(
            name=name,
            metadata={"embedding_model": target_model, "dimension": target_dim, "is_mock": is_mock},
        )


def get_vectorstore(
    persist_directory: Optional[str] = None,
    collection_name: Optional[str] = None,
    embedding_function: Optional[Embeddings] = None,
) -> Chroma:
    """Return a LangChain Chroma vectorstore wrapper for similarity search and ingestion."""
    emb = embedding_function or get_embedding_function()
    is_mock = is_embedding_mock(emb)
    client = get_chroma_client(persist_directory=persist_directory, is_mock=is_mock)
    name = collection_name or CHROMA_COLLECTION_NAME

    target_model = getattr(emb, "model", MOCK_EMBEDDING_MODEL_NAME if is_mock else GEMINI_EMBEDDING_MODEL)

    # Ensure collection metadata matches current model requirements
    get_or_create_collection(
        client=client,
        collection_name=name,
        embedding_model=target_model,
        dimension=EMBEDDING_DIMENSION,
        is_mock=is_mock,
    )

    return Chroma(
        client=client,
        collection_name=name,
        embedding_function=emb,
    )


def add_documents_to_vectorstore(
    documents: List[Document],
    persist_directory: Optional[str] = None,
    collection_name: Optional[str] = None,
    embedding_function: Optional[Embeddings] = None,
    overwrite: bool = False,
) -> Tuple[int, int]:
    """Add document chunks to Chroma with deduplication.

    Returns:
        Tuple of (inserted_chunk_count, skipped_doc_count)
    """
    if not documents:
        return 0, 0

    emb = embedding_function or get_embedding_function()
    is_mock = is_embedding_mock(emb)
    client = get_chroma_client(persist_directory=persist_directory, is_mock=is_mock)
    name = collection_name or CHROMA_COLLECTION_NAME
    target_model = getattr(emb, "model", MOCK_EMBEDDING_MODEL_NAME if is_mock else GEMINI_EMBEDDING_MODEL)

    col = get_or_create_collection(
        client=client,
        collection_name=name,
        embedding_model=target_model,
        dimension=EMBEDDING_DIMENSION,
        is_mock=is_mock,
    )

    # Group incoming chunks by doc_id
    docs_by_id: Dict[str, List[Document]] = {}
    for doc in documents:
        doc_id = doc.metadata.get("doc_id", "doc")
        docs_by_id.setdefault(doc_id, []).append(doc)

    vectorstore = get_vectorstore(
        persist_directory=persist_directory,
        collection_name=name,
        embedding_function=emb,
    )

    total_inserted = 0
    total_skipped = 0

    for doc_id, chunk_list in docs_by_id.items():
        # Check if doc_id already exists in collection
        existing = col.get(where={"doc_id": doc_id})
        existing_ids = existing.get("ids") or []

        if existing_ids:
            if not overwrite:
                logger.info("Document '%s' already exists with %d chunks. Skipping duplicate.", doc_id, len(existing_ids))
                total_skipped += 1
                continue
            else:
                logger.info("Overwriting document '%s'. Deleting %d existing chunks.", doc_id, len(existing_ids))
                col.delete(ids=existing_ids)

        # Prepare deterministic chunk IDs
        chunk_ids = [
            doc.metadata.get("chunk_id") or f"{doc_id}_chunk_{i}"
            for i, doc in enumerate(chunk_list)
        ]

        # Add documents to Chroma via LangChain wrapper
        vectorstore.add_documents(documents=chunk_list, ids=chunk_ids)
        total_inserted += len(chunk_list)

    return total_inserted, total_skipped


def delete_document_by_id(
    doc_id: str,
    persist_directory: Optional[str] = None,
    collection_name: Optional[str] = None,
) -> int:
    """Delete all chunks belonging to a document ID. Returns count of deleted chunks."""
    client = get_chroma_client(persist_directory)
    name = collection_name or CHROMA_COLLECTION_NAME
    try:
        col = client.get_collection(name=name)
    except Exception:
        return 0

    existing = col.get(where={"doc_id": doc_id})
    existing_ids = existing.get("ids") or []
    if existing_ids:
        col.delete(ids=existing_ids)
        logger.info("Deleted %d chunks for document '%s'", len(existing_ids), doc_id)
        return len(existing_ids)
    return 0


def list_ingested_documents(
    persist_directory: Optional[str] = None,
    collection_name: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Return a summary of all unique documents currently stored in the vector collection."""
    client = get_chroma_client(persist_directory)
    name = collection_name or CHROMA_COLLECTION_NAME
    try:
        col = client.get_collection(name=name)
    except Exception:
        return []

    all_records = col.get(include=["metadatas"])
    metadatas = all_records.get("metadatas") or []

    doc_map: Dict[str, Dict[str, Any]] = {}
    for meta in metadatas:
        if not meta:
            continue
        doc_id = meta.get("doc_id", "unknown")
        fn = meta.get("filename", "unknown")
        ft = meta.get("file_type") or Path(fn).suffix.lstrip(".").lower() or "txt"
        if ft == "markdown":
            ft = "md"
        if doc_id not in doc_map:
            doc_map[doc_id] = {
                "doc_id": doc_id,
                "filename": fn,
                "file_type": ft,
                "category": meta.get("category", "event_planning"),
                "source": meta.get("source", "unknown"),
                "upload_date": meta.get("upload_date"),
                "chunk_count": 0,
            }
        doc_map[doc_id]["chunk_count"] += 1

    return list(doc_map.values())


def get_collection_stats(
    persist_directory: Optional[str] = None,
    collection_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Return statistical summary of the Chroma collection."""
    client = get_chroma_client(persist_directory)
    name = collection_name or CHROMA_COLLECTION_NAME
    try:
        col = client.get_collection(name=name)
        total_chunks = col.count()
        emb_model = (col.metadata or {}).get("embedding_model", GEMINI_EMBEDDING_MODEL)
        dim = (col.metadata or {}).get("dimension", EMBEDDING_DIMENSION)
    except Exception:
        total_chunks = 0
        emb_model = GEMINI_EMBEDDING_MODEL
        dim = EMBEDDING_DIMENSION

    documents = list_ingested_documents(persist_directory=persist_directory, collection_name=name)

    categories_count: Dict[str, int] = {}
    for doc in documents:
        cat = doc.get("category", "unknown")
        categories_count[cat] = categories_count.get(cat, 0) + doc.get("chunk_count", 0)

    return {
        "status": "healthy",
        "collection_name": name,
        "persist_directory": persist_directory or CHROMA_PERSIST_DIRECTORY,
        "embedding_model": emb_model,
        "dimension": dim,
        "total_chunks": total_chunks,
        "total_documents": len(documents),
        "categories_breakdown": categories_count,
    }


def reset_collection(
    persist_directory: Optional[str] = None,
    collection_name: Optional[str] = None,
) -> None:
    """Completely wipe and recreate the Chroma collection for a deliberate rebuild."""
    client = get_chroma_client(persist_directory)
    name = collection_name or CHROMA_COLLECTION_NAME
    try:
        client.delete_collection(name=name)
        logger.info("Deleted collection '%s' for deliberate rebuild.", name)
    except Exception:
        pass

    get_or_create_collection(client=client, collection_name=name)
