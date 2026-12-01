"""FastAPI REST endpoints for RAG document ingestion, semantic search, download, and viewing."""
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import FileResponse, PlainTextResponse, Response

from backend.api.deps import get_current_user
from backend.core.config import settings
from backend.core.rate_limit import rate_limit
from database.models import UserModel
from backend.schemas.rag import (
    RagIngestTextRequest,
    RagIngestResponse,
    RagSearchRequest,
    RagSearchResponse,
    RagSearchResultItem,
    RagDocumentItem,
    RagDocumentDetailResponse,
    RagStatusResponse,
)
from rag.config import MAX_UPLOAD_SIZE_BYTES, SUPPORTED_EXTENSIONS
from rag.service import default_rag_service, _validate_doc_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["RAG"])


@router.get("/status", response_model=RagStatusResponse, summary="Get RAG vector database status")
def get_rag_status():
    """Return health, chunk count, unique document count, and embedding model of the vector store."""
    try:
        stats = default_rag_service.get_status()
        return RagStatusResponse(**stats)
    except Exception as exc:
        logger.error("Failed to fetch RAG status: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unable to retrieve vector store status: {exc}",
        )


@router.post(
    "/ingest",
    response_model=RagIngestResponse,
    summary="Ingest raw text into knowledge base",
    dependencies=[Depends(rate_limit("rag_write", lambda: settings.RATE_LIMIT_RAG_WRITE_MAX))],
)
def ingest_text_document(
    request: RagIngestTextRequest,
    current_user: UserModel = Depends(get_current_user),
):
    """Chunk, embed, and store a plain-text document in ChromaDB and persistent storage."""
    if len(request.content.encode("utf-8")) > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Content exceeds maximum allowable size of {MAX_UPLOAD_SIZE_BYTES // (1024*1024)} MB.",
        )

    try:
        result = default_rag_service.ingest_text(
            text=request.content,
            title=request.title,
            category=request.category,
            overwrite=request.overwrite,
        )
        return RagIngestResponse(
            status=result["status"],
            doc_id=result["doc_id"],
            filename=result["filename"],
            category=result["category"],
            file_type=result.get("file_type", "txt"),
            chunks_inserted=result["chunks_inserted"],
            docs_skipped=result.get("docs_skipped", 0),
            storage_path=result.get("storage_path"),
        )
    except HTTPException:
        raise
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        )
    except Exception as exc:
        logger.error("Text ingestion failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document ingestion failed: {exc}",
        )


@router.post(
    "/upload",
    response_model=RagIngestResponse,
    summary="Upload and ingest a document file",
    dependencies=[Depends(rate_limit("rag_write", lambda: settings.RATE_LIMIT_RAG_WRITE_MAX))],
)
async def upload_document_file(
    file: UploadFile = File(..., description="Document file (.txt, .md, .pdf, .docx)"),
    category: str = Form("event_planning", description="Knowledge base category"),
    overwrite: bool = Form(False, description="Overwrite if already exists"),
    current_user: UserModel = Depends(get_current_user),
):
    """Upload a TXT, Markdown, PDF, or DOCX document file to chunk, ingest, and persist."""
    try:
        content = await file.read()
        if not content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty.",
            )

        if len(content) > MAX_UPLOAD_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds maximum allowable size of {MAX_UPLOAD_SIZE_BYTES // (1024*1024)} MB.",
            )

        filename = file.filename or "uploaded_document.txt"
        ext = "." + filename.split(".")[-1].lower() if "." in filename else ""
        if ext not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file format '{ext}'. Supported formats: {', '.join(SUPPORTED_EXTENSIONS)}",
            )

        result = default_rag_service.ingest_bytes(
            content=content,
            filename=filename,
            category=category,
            overwrite=overwrite,
        )

        return RagIngestResponse(
            status=result["status"],
            doc_id=result["doc_id"],
            filename=result["filename"],
            category=result["category"],
            file_type=result.get("file_type", "txt"),
            chunks_inserted=result["chunks_inserted"],
            docs_skipped=result.get("docs_skipped", 0),
            storage_path=result.get("storage_path"),
        )
    except HTTPException:
        raise
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        )
    except Exception as exc:
        logger.error("File upload ingestion failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"File ingestion failed: {exc}",
        )


@router.post("/search", response_model=RagSearchResponse, summary="Semantic similarity search")
def search_rag(request: RagSearchRequest):
    """Retrieve top-k relevant knowledge chunks matching the query string."""
    try:
        results = default_rag_service.search(
            query=request.query,
            category=request.category,
            top_k=request.top_k,
            score_threshold=request.score_threshold,
        )

        items = [
            RagSearchResultItem(
                content=r["content"],
                category=r["category"],
                source=r["source"],
                filename=r["filename"],
                file_type=r.get("file_type", "txt"),
                page=r.get("page"),
                chunk_id=r.get("chunk_id"),
                doc_id=r.get("doc_id"),
                chunk_index=r.get("chunk_index"),
                total_chunks=r.get("total_chunks"),
                storage_path=r.get("storage_path"),
                score=r["score"],
            )
            for r in results
        ]

        return RagSearchResponse(
            query=request.query,
            category=request.category,
            results_count=len(items),
            results=items,
        )
    except Exception as exc:
        logger.error("RAG search failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Semantic search failed: {exc}",
        )


@router.get("/documents", response_model=List[RagDocumentItem], summary="List ingested documents")
def list_documents():
    """List all unique documents currently stored in the knowledge base."""
    try:
        docs = default_rag_service.list_documents()
        return [RagDocumentItem(**d) for d in docs]
    except Exception as exc:
        logger.error("Failed listing documents: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unable to list documents: {exc}",
        )


@router.get("/documents/{document_id}/download", summary="Download original document file")
def download_document(document_id: str):
    """Download the original uploaded or seeded document file with path traversal security."""
    if not document_id or ".." in document_id or "/" in document_id or "\\" in document_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid document identifier.",
        )

    try:
        file_info = default_rag_service.get_document_file(document_id)
        if file_info and file_info.get("path"):
            return FileResponse(
                path=file_info["path"],
                media_type=file_info.get("media_type", "application/octet-stream"),
                filename=file_info.get("filename", f"{document_id}.txt"),
            )

        # Fallback: check if document text is in vector store
        doc_content = default_rag_service.get_document_content(document_id)
        if doc_content:
            fn = doc_content.get("filename") or f"{document_id}.txt"
            return Response(
                content=doc_content["extracted_text"].encode("utf-8"),
                media_type="text/plain; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{fn}"'},
            )

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document file not found for ID '{document_id}'.",
        )
    except PermissionError as perm_err:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(perm_err),
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Error serving document download for %s: %s", document_id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve document: {exc}",
        )


@router.get("/documents/{document_id}/content", response_model=RagDocumentDetailResponse, summary="Get full document content and chunks")
def get_document_content(document_id: str):
    """Retrieve complete extracted text and metadata for a document."""
    if not document_id or ".." in document_id or "/" in document_id or "\\" in document_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid document identifier.",
        )

    try:
        content_data = default_rag_service.get_document_content(document_id)
        if not content_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document '{document_id}' not found in knowledge base.",
            )
        return RagDocumentDetailResponse(**content_data)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed fetching document content for %s: %s", document_id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch document content: {exc}",
        )


@router.get("/documents/{document_id}/preview", summary="Preview document inline")
def preview_document(document_id: str):
    """Serve document file inline for browser preview (e.g. PDF viewer or raw text)."""
    if not document_id or ".." in document_id or "/" in document_id or "\\" in document_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid document identifier.",
        )

    try:
        file_info = default_rag_service.get_document_file(document_id)
        if file_info and file_info.get("path"):
            return FileResponse(
                path=file_info["path"],
                media_type=file_info.get("media_type", "application/octet-stream"),
                headers={"Content-Disposition": f'inline; filename="{file_info["filename"]}"'},
            )

        # Fallback to plain text response from extracted content
        doc_content = default_rag_service.get_document_content(document_id)
        if doc_content:
            return PlainTextResponse(
                content=doc_content["extracted_text"],
                media_type="text/plain; charset=utf-8",
            )

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{document_id}' not found for preview.",
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Error serving document preview for %s: %s", document_id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Preview failed: {exc}",
        )


@router.delete("/documents/{document_id}", summary="Delete document by ID")
def delete_document(
    document_id: str,
    current_user: UserModel = Depends(get_current_user),
):
    """Delete all chunks and stored raw file associated with the specified document ID."""
    try:
        clean_id = _validate_doc_id(document_id)
        result = default_rag_service.delete_document(doc_id=clean_id)
        if result["chunks_deleted"] == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No document found with ID '{clean_id}'.",
            )
        return {
            "status": "success",
            "message": f"Successfully deleted {result['chunks_deleted']} chunks for document '{clean_id}'.",
            "document_id": clean_id,
        }
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(val_err),
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Failed deleting document: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete document: {exc}",
        )
