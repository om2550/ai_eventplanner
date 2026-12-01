"""Pydantic schemas for RAG endpoints: ingestion, search, status, and documents."""
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field


class RagIngestTextRequest(BaseModel):
    """Schema for ingesting a plain-text document into the knowledge base."""
    title: str = Field(..., min_length=2, max_length=150, description="Document title or identifier")
    content: str = Field(..., min_length=10, description="Raw document text content to be chunked and embedded")
    category: str = Field(default="event_planning", description="Knowledge category")
    overwrite: bool = Field(default=False, description="Whether to overwrite if document ID already exists")


class RagIngestResponse(BaseModel):
    """Schema for document ingestion response."""
    status: str
    doc_id: str
    filename: str
    category: str
    file_type: Optional[str] = "txt"
    chunks_inserted: int
    docs_skipped: int = 0
    storage_path: Optional[str] = None
    message: Optional[str] = None


class RagSearchRequest(BaseModel):
    """Schema for querying semantic similarity against the knowledge base."""
    query: str = Field(..., min_length=2, description="Search query string")
    category: Optional[str] = Field(default=None, description="Optional category filter")
    top_k: int = Field(default=3, ge=1, le=20, description="Number of top chunks to retrieve")
    score_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Minimum similarity score")


class RagSearchResultItem(BaseModel):
    """Individual chunk match returned by semantic retrieval."""
    content: str
    category: str
    source: str
    filename: str
    file_type: Optional[str] = "txt"
    page: Optional[int] = None
    chunk_id: Optional[str] = None
    doc_id: Optional[str] = None
    chunk_index: Optional[int] = None
    total_chunks: Optional[int] = None
    storage_path: Optional[str] = None
    score: float


class RagSearchResponse(BaseModel):
    """Complete response returned by RAG similarity search."""
    query: str
    category: Optional[str] = None
    results_count: int
    results: List[RagSearchResultItem]


class RagDocumentItem(BaseModel):
    """Summary of an ingested document."""
    doc_id: str
    filename: str
    category: str
    source: str
    file_type: Optional[str] = "txt"
    has_raw_file: Optional[bool] = True
    upload_date: Optional[str] = None
    chunk_count: int


class RagChunkDetail(BaseModel):
    """Individual chunk within a complete document view."""
    chunk_id: Optional[str] = None
    chunk_index: Optional[int] = 0
    page: Optional[int] = None
    content: str


class RagDocumentDetailResponse(BaseModel):
    """Full detail of a document including complete extracted text and chunk breakdown."""
    doc_id: str
    filename: str
    category: str
    file_type: str = "txt"
    upload_date: Optional[str] = None
    total_chunks: int
    extracted_text: str
    has_raw_file: bool = False
    file_size: int = 0
    chunks: List[RagChunkDetail] = []


class RagStatusResponse(BaseModel):
    """Vector database health and statistics."""
    status: str
    collection_name: str
    persist_directory: str
    embedding_model: str
    dimension: int
    total_chunks: int
    total_documents: int
    categories_breakdown: Dict[str, int]
