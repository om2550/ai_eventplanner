"""Comprehensive test suite for RAG Document Viewing: Open, Preview, and Download."""
import io
import os
import shutil
import tempfile
from pathlib import Path
from typing import Generator
import pytest
from fastapi import HTTPException
from fastapi.responses import FileResponse, PlainTextResponse, Response
import pypdf
import docx

from rag.config import EMBEDDING_DIMENSION, RAG_DOCUMENTS_DIR
from rag.embeddings import DeterministicMockEmbeddings
from rag.loader import load_document_bytes, _sanitize_filename, _generate_doc_id
from rag.service import RagService, default_rag_service
from backend.api.v1.endpoints.rag import download_document, get_document_content, preview_document
from frontend.api_client import api_client


@pytest.fixture
def temp_rag_env() -> Generator[RagService, None, None]:
    """Provide an isolated temporary environment for ChromaDB and raw document storage."""
    temp_dir = tempfile.mkdtemp(prefix="test_rag_view_")
    chroma_dir = os.path.join(temp_dir, "chroma")
    docs_dir = Path(os.path.join(temp_dir, "docs"))
    docs_dir.mkdir(parents=True, exist_ok=True)

    mock_emb = DeterministicMockEmbeddings(dimension=EMBEDDING_DIMENSION)
    service = RagService(
        persist_directory=chroma_dir,
        collection_name="test_viewing_knowledge",
        embedding_function=mock_emb,
        documents_dir=docs_dir,
    )

    yield service

    import gc
    gc.collect()
    shutil.rmtree(temp_dir, ignore_errors=True)


# -----------------------------------------------------------------------------
# 1. Document Ingestion and Raw File Storage
# -----------------------------------------------------------------------------

def test_txt_document_ingestion_and_raw_persistence(temp_rag_env: RagService):
    """Verify that TXT document is embedded and raw file is persisted in documents_dir."""
    content = b"Catering protocol: Segregate vegetarian and non-vegetarian food counters.\nProvide clear allergen labels."
    filename = "catering_guidelines.txt"

    res = temp_rag_env.ingest_bytes(content=content, filename=filename, category="catering")
    assert res["status"] == "success"
    doc_id = res["doc_id"]
    assert doc_id.startswith("catering_guidelines_")
    assert res["file_type"] == "txt"
    assert res["chunks_inserted"] >= 1

    # Verify raw file exists on disk
    file_info = temp_rag_env.get_document_file(doc_id)
    assert file_info is not None
    assert Path(file_info["path"]).is_file()
    assert file_info["filename"] == "catering_guidelines.txt"
    assert file_info["media_type"] == "text/plain; charset=utf-8"
    assert file_info["file_size"] == len(content)


def test_pdf_document_ingestion_and_chunk_grouping(temp_rag_env: RagService):
    """Verify PDF raw file persistence and document loader handling."""
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.add_blank_page(width=72, height=72)
    pdf_stream = io.BytesIO()
    writer.write(pdf_stream)
    pdf_bytes = pdf_stream.getvalue()

    # Test load_document_bytes with valid PDF
    chunks = load_document_bytes(content=pdf_bytes, filename="venue_regulations.pdf", category="venue_information")
    assert isinstance(chunks, list)

    # Test raw PDF file persistence and retrieval
    doc_id = "venue_regulations_abcd1234ef56"
    saved = temp_rag_env.save_raw_document(content=pdf_bytes, filename="venue_regulations.pdf", doc_id=doc_id)
    assert saved.is_file()

    file_info = temp_rag_env.get_document_file(doc_id)
    assert file_info is not None
    assert file_info["media_type"] == "application/pdf"
    assert file_info["filename"] == "venue_regulations.pdf"
    assert file_info["file_size"] == len(pdf_bytes)


def test_docx_document_ingestion(temp_rag_env: RagService):
    """Verify DOCX document extraction and file persistence."""
    doc = docx.Document()
    doc.add_heading("Wedding Decoration Blueprint", 0)
    doc.add_paragraph("Mandap stage design requires 20ft by 15ft minimum footprint.")
    stream = io.BytesIO()
    doc.save(stream)
    docx_bytes = stream.getvalue()

    res = temp_rag_env.ingest_bytes(content=docx_bytes, filename="decor_blueprint.docx", category="decoration")
    assert res["status"] == "success"
    doc_id = res["doc_id"]
    assert res["file_type"] == "docx"

    file_info = temp_rag_env.get_document_file(doc_id)
    assert file_info is not None
    assert file_info["media_type"] == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    assert file_info["filename"] == "decor_blueprint.docx"


# -----------------------------------------------------------------------------
# 2. Document Content Reconstruction & Chunk Metadata
# -----------------------------------------------------------------------------

def test_document_content_retrieval_and_reconstruction(temp_rag_env: RagService):
    """Verify full document content is reconstructed from ChromaDB chunks."""
    long_text = (
        "Section 1: Event timeline starts 6 months prior to celebration.\n\n"
        "Section 2: Vendor deposits must be secured 90 days before the event.\n\n"
        "Section 3: Final guest count reconciliation happens 14 days in advance."
    )
    res = temp_rag_env.ingest_text(text=long_text, title="Timeline Blueprint", category="event_planning")
    doc_id = res["doc_id"]

    doc_content = temp_rag_env.get_document_content(doc_id)
    assert doc_content is not None
    assert doc_content["doc_id"] == doc_id
    assert doc_content["category"] == "event_planning"
    assert doc_content["file_type"] == "txt"
    assert doc_content["total_chunks"] >= 1
    assert "Vendor deposits must be secured" in doc_content["extracted_text"]
    assert doc_content["has_raw_file"] is True
    assert doc_content["file_size"] > 0
    assert len(doc_content["chunks"]) >= 1


# -----------------------------------------------------------------------------
# 3. Path Traversal Defense and Security
# -----------------------------------------------------------------------------

def test_path_traversal_prevention_in_service(temp_rag_env: RagService):
    """Verify that path traversal strings are strictly rejected."""
    traversal_attacks = [
        "../../etc/passwd",
        "..\\..\\windows\\win.ini",
        "doc/../../../secret.txt",
        "../data/event_planner.db",
        "doc/subpath/../../data",
    ]
    for attack in traversal_attacks:
        with pytest.raises(ValueError):
            temp_rag_env.get_document_file(attack)

        with pytest.raises(ValueError):
            temp_rag_env.get_document_content(attack)


def test_download_endpoint_security_and_traversal():
    """Verify that the FastAPI download endpoint rejects traversal attempts and invalid IDs."""
    # Test path traversal parameter validation
    with pytest.raises(HTTPException) as excinfo:
        download_document("../../etc/passwd")
    assert excinfo.value.status_code == 400
    assert "Invalid document identifier" in excinfo.value.detail

    with pytest.raises(HTTPException) as excinfo:
        download_document("..\\..\\windows\\win.ini")
    assert excinfo.value.status_code == 400

    # Test non-existent document 404
    with pytest.raises(HTTPException) as excinfo:
        download_document("nonexistent_doc_id_999999999")
    assert excinfo.value.status_code == 404


def test_content_and_preview_endpoints_traversal():
    """Verify that content and preview endpoints block traversal attempts."""
    with pytest.raises(HTTPException) as excinfo:
        get_document_content("../../../etc/shadow")
    assert excinfo.value.status_code == 400

    with pytest.raises(HTTPException) as excinfo:
        preview_document("../../../etc/shadow")
    assert excinfo.value.status_code == 400


# -----------------------------------------------------------------------------
# 4. End-to-End Download, Content & Preview with Pre-Seeded Knowledge
# -----------------------------------------------------------------------------

def test_seed_knowledge_base_and_download():
    """Verify pre-seeded documents can be found, downloaded, and previewed."""
    # Seed knowledge base if not already seeded
    default_rag_service.seed_knowledge_base_directory("knowledge_base")
    docs = default_rag_service.list_documents()
    assert len(docs) > 0

    first_doc = docs[0]
    doc_id = first_doc["doc_id"]

    # Test get_document_file
    file_info = default_rag_service.get_document_file(doc_id)
    assert file_info is not None
    assert Path(file_info["path"]).is_file()
    assert file_info["media_type"] in [
        "text/plain; charset=utf-8",
        "text/markdown; charset=utf-8",
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ]

    # Test download endpoint handler
    resp = download_document(doc_id)
    assert isinstance(resp, (FileResponse, Response))
    if isinstance(resp, FileResponse):
        assert Path(resp.path).is_file()

    # Test content endpoint handler
    content_resp = get_document_content(doc_id)
    assert content_resp.doc_id == doc_id
    assert len(content_resp.extracted_text) > 0
    assert content_resp.total_chunks >= 1

    # Test preview endpoint handler
    preview_resp = preview_document(doc_id)
    assert isinstance(preview_resp, (FileResponse, PlainTextResponse))


# -----------------------------------------------------------------------------
# 5. Frontend API Client Download & Content Methods
# -----------------------------------------------------------------------------

def test_api_client_download_and_content_retrieval():
    """Verify that api_client.download_rag_document and get_rag_document_content work reliably."""
    docs = default_rag_service.list_documents()
    assert len(docs) > 0
    test_id = docs[0]["doc_id"]

    # Test api_client download
    dl_result = api_client.download_rag_document(test_id)
    assert dl_result is not None
    raw_bytes, dl_filename, mime_type = dl_result
    assert isinstance(raw_bytes, bytes)
    assert len(raw_bytes) > 0
    assert len(dl_filename) > 0
    assert mime_type in [
        "text/plain; charset=utf-8",
        "text/markdown; charset=utf-8",
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ]

    # Test api_client content
    content_data = api_client.get_rag_document_content(test_id)
    assert content_data is not None
    assert "extracted_text" in content_data
    assert len(content_data["extracted_text"]) > 0


# -----------------------------------------------------------------------------
# 6. Filename Sanitization and doc_id generation
# -----------------------------------------------------------------------------

def test_filename_sanitization_and_doc_id():
    """Verify filename sanitization removes paths, hidden dots, and special characters."""
    assert _sanitize_filename("../../hack.txt") == "hack.txt"
    assert _sanitize_filename("..\\..\\payload.exe") == "payload.exe"
    assert _sanitize_filename(".hidden_doc.pdf") == "hidden_doc.pdf"
    assert _sanitize_filename("valid_presentation.md") == "valid_presentation.md"

    # Verify deterministic doc_id
    b = b"Test deterministic doc_id generation content"
    id1 = _generate_doc_id(b, "my file.txt")
    id2 = _generate_doc_id(b, "my file.txt")
    assert id1 == id2
    assert id1.startswith("my_file_")
