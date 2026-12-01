"""Automated test suite for RAG module: ChromaDB persistence, embeddings, retrieval, and FastAPI endpoints."""
import os
import shutil
import tempfile
from typing import Generator
import pytest
from fastapi.testclient import TestClient

from rag.config import EMBEDDING_DIMENSION
from rag.embeddings import DeterministicMockEmbeddings, get_embedding_function
from rag.splitter import clean_text, split_text_into_chunks
from rag.loader import load_document_bytes
from rag.retriever import format_retrieved_context, search_knowledge_base
from rag.service import RagService
from rag.vectorstore import get_or_create_collection, get_chroma_client
from backend.main import app
from backend.api.deps import get_db
from database.session import Base
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from ai.schemas import EventPlanSchema, PaletteColorSchema
from ai.planner import generate_event_plan


@pytest.fixture
def rag_auth_headers():
    """Provide authenticated Bearer headers against an isolated in-memory SQLite DB."""
    prev_overrides = app.dependency_overrides.copy()
    eng = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingLocal = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    Base.metadata.create_all(bind=eng)

    def _override_db():
        db = TestingLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)
        reg = client.post("/api/v1/auth/register", json={
            "full_name": "RAG Tester",
            "email": "rag_tester@example.com",
            "username": "rag_tester",
            "password": "Password123!",
            "confirm_password": "Password123!",
            "terms_accepted": True,
        })
        assert reg.status_code == 201
        yield {"Authorization": f"Bearer {reg.json()['access_token']}"}
    finally:
        app.dependency_overrides = prev_overrides
        Base.metadata.drop_all(bind=eng)
        eng.dispose()


@pytest.fixture
def temp_chroma_dir() -> Generator[str, None, None]:
    """Provide an isolated temporary directory for ChromaDB storage during tests."""
    temp_dir = tempfile.mkdtemp(prefix="test_chroma_")
    yield temp_dir
    import gc
    gc.collect()
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def rag_service(temp_chroma_dir: str) -> RagService:
    """Instantiate a RagService backed by temporary Chroma storage and deterministic mock embeddings."""
    mock_emb = DeterministicMockEmbeddings(dimension=EMBEDDING_DIMENSION)
    return RagService(
        persist_directory=temp_chroma_dir,
        collection_name="test_event_knowledge",
        embedding_function=mock_emb,
    )


# -----------------------------------------------------------------------------
# 1. Text Cleaning and Chunking Tests
# -----------------------------------------------------------------------------

def test_clean_text_normalizes_whitespace_and_nulls():
    raw = "Header\x00\r\n\r\n\r\nLine with trailing spaces   \r\n\r\nBody text."
    cleaned = clean_text(raw)
    assert "\x00" not in cleaned
    assert "\r" not in cleaned
    assert "\n\n\n" not in cleaned
    assert "Line with trailing spaces" in cleaned


def test_split_text_into_chunks_generates_metadata():
    text = (
        "Catering guidelines for seated dinners require meticulous planning. "
        "Each guest needs proper spacing and timely course delivery. "
        "Dietary requirements must be confirmed 2 weeks in advance."
    )
    metadata = {"doc_id": "test_doc_1", "category": "catering", "source": "catering.txt"}
    chunks = split_text_into_chunks(text, metadata, chunk_size=80, chunk_overlap=20)

    assert len(chunks) >= 1
    for idx, chunk in enumerate(chunks):
        assert chunk.metadata["doc_id"] == "test_doc_1"
        assert chunk.metadata["category"] == "catering"
        assert chunk.metadata["chunk_index"] == idx
        assert chunk.metadata["chunk_id"] == f"test_doc_1_chunk_{idx}"
        assert chunk.metadata["total_chunks"] == len(chunks)


# -----------------------------------------------------------------------------
# 2. Document Loading Tests
# -----------------------------------------------------------------------------

def test_load_document_bytes_txt():
    content = b"Sample text for event planning.\nSpace requirements: 2.5 sqm per guest."
    chunks = load_document_bytes(content, filename="planning.txt", category="event_planning")
    assert len(chunks) >= 1
    assert chunks[0].metadata["category"] == "event_planning"
    assert chunks[0].metadata["filename"] == "planning.txt"
    assert "Space requirements" in chunks[0].page_content


def test_load_document_bytes_unsupported_format_raises_error():
    content = b"Binary data"
    with pytest.raises(ValueError, match="Unsupported file format"):
        load_document_bytes(content, filename="archive.zip", category="event_planning")


# -----------------------------------------------------------------------------
# 3. Deterministic Mock Embeddings Tests
# -----------------------------------------------------------------------------

def test_deterministic_mock_embeddings_unit_normalized():
    emb = DeterministicMockEmbeddings(dimension=EMBEDDING_DIMENSION)
    vec1 = emb.embed_query("Seated banquet planning guidelines")
    vec2 = emb.embed_query("Seated banquet planning guidelines")
    vec3 = emb.embed_query("Completely unrelated rock concert sound setup")

    assert len(vec1) == EMBEDDING_DIMENSION
    assert vec1 == vec2  # Exactly deterministic for identical string
    assert vec1 != vec3  # Distinct vectors for different strings

    # Check unit norm (sum of squares ~ 1.0)
    norm_sq = sum(x * x for x in vec1)
    assert abs(norm_sq - 1.0) < 1e-4


# -----------------------------------------------------------------------------
# 4. Ingestion, Duplicate Prevention, and Persistence Tests
# -----------------------------------------------------------------------------

def test_ingest_text_and_duplicate_prevention(rag_service: RagService):
    text_content = (
        "Venue Selection Criteria:\n"
        "1. Check ceiling height for decorative floral arches.\n"
        "2. Ensure minimum 32A three-phase electrical supply for stage lighting."
    )
    # Initial ingestion
    res1 = rag_service.ingest_text(
        text=text_content,
        title="Venue Electrical Guide",
        category="venue_information",
        overwrite=False,
    )
    assert res1["status"] == "success"
    assert res1["chunks_inserted"] >= 1
    doc_id = res1["doc_id"]

    # Duplicate ingestion with overwrite=False
    res2 = rag_service.ingest_text(
        text=text_content,
        title="Venue Electrical Guide",
        category="venue_information",
        overwrite=False,
    )
    assert res2["status"] == "skipped"
    assert res2["chunks_inserted"] == 0
    assert res2["docs_skipped"] == 1

    # Overwrite ingestion
    res3 = rag_service.ingest_text(
        text=text_content,
        title="Venue Electrical Guide",
        category="venue_information",
        overwrite=True,
    )
    assert res3["status"] == "success"
    assert res3["chunks_inserted"] >= 1


def test_persistence_after_reopening_vectorstore(temp_chroma_dir: str):
    mock_emb = DeterministicMockEmbeddings(dimension=EMBEDDING_DIMENSION)
    service1 = RagService(persist_directory=temp_chroma_dir, embedding_function=mock_emb)
    res = service1.ingest_text(
        text="Checklist benchmark: Confirm guest dietary profiles 2 weeks before the event.",
        title="Timeline Benchmarks",
        category="event_checklists",
    )
    assert res["status"] == "success"
    stats1 = service1.get_status()
    assert stats1["total_chunks"] >= 1

    # Simulate closing and reopening against same directory
    import gc
    del service1
    gc.collect()

    service2 = RagService(persist_directory=temp_chroma_dir, embedding_function=mock_emb)
    stats2 = service2.get_status()
    assert stats2["total_chunks"] == stats1["total_chunks"]
    docs = service2.list_documents()
    assert len(docs) == 1
    assert docs[0]["category"] == "event_checklists"


# -----------------------------------------------------------------------------
# 5. Semantic Retrieval and Metadata Filtering Tests
# -----------------------------------------------------------------------------

def test_semantic_search_with_category_filtering(rag_service: RagService):
    rag_service.ingest_text(
        text="Buffet lines: 1 double-sided station per 75 to 100 guests.",
        title="Catering Line Rules",
        category="catering",
    )
    rag_service.ingest_text(
        text="Lighting recommendations: Warm pin-spotting (2700K) highlights floral centerpieces.",
        title="Decor Lighting Rules",
        category="decoration",
    )

    # Search with catering filter
    catering_hits = rag_service.search("buffet service station", category="catering", top_k=2)
    assert len(catering_hits) >= 1
    assert all(h["category"] == "catering" for h in catering_hits)
    assert 0.0 <= catering_hits[0]["score"] <= 1.0

    # Search with decoration filter
    decor_hits = rag_service.search("pin spotting lights", category="decoration", top_k=2)
    assert len(decor_hits) >= 1
    assert all(h["category"] == "decoration" for h in decor_hits)


def test_empty_retrieval_safe_handling(rag_service: RagService):
    # Search on empty vectorstore returns empty list without errors
    hits = rag_service.search("Any query on empty collection", top_k=5)
    assert hits == []

    # Safe formatting check
    formatted = format_retrieved_context(hits)
    assert "STATUS: NO_DOCUMENTS_FOUND" in formatted
    assert "<REFERENCE_KNOWLEDGE_BASE>" in formatted


def test_format_retrieved_context_untrusted_framing():
    chunks = [{
        "content": "Reserve 5-10% of total budget for unexpected contingencies.",
        "category": "budgeting",
        "source": "budget_guide.txt",
        "filename": "budget_guide.txt",
        "page": 1,
        "score": 0.88,
    }]
    formatted = format_retrieved_context(chunks)
    assert "IMPORTANT SECURITY & COMPLIANCE NOTICE" in formatted
    assert "Category: budgeting" in formatted
    assert "Source: budget_guide.txt" in formatted
    assert "5-10% of total budget" in formatted


# -----------------------------------------------------------------------------
# 6. Document Deletion Tests
# -----------------------------------------------------------------------------

def test_delete_document_by_id(rag_service: RagService):
    res = rag_service.ingest_text(
        text="Temporary notes on acoustic paneling for high ceilings.",
        title="Acoustic Notes",
        category="venue_information",
    )
    doc_id = res["doc_id"]
    assert rag_service.get_status()["total_documents"] == 1

    del_res = rag_service.delete_document(doc_id)
    assert del_res["status"] == "success"
    assert del_res["chunks_deleted"] >= 1
    assert rag_service.get_status()["total_documents"] == 0


# -----------------------------------------------------------------------------
# 7. Embedding Model Mismatch Guard
# -----------------------------------------------------------------------------

def test_embedding_model_mismatch_raises_informative_error(temp_chroma_dir: str):
    client = get_chroma_client(temp_chroma_dir)
    # Create collection with model A
    get_or_create_collection(
        client=client,
        collection_name="mismatch_test_col",
        embedding_model="model-version-a",
        dimension=1536,
    )

    # Attempting to load with model B must raise ValueError requiring deliberate rebuild
    with pytest.raises(ValueError, match="deliberate collection rebuild"):
        get_or_create_collection(
            client=client,
            collection_name="mismatch_test_col",
            embedding_model="model-version-b",
            dimension=3072,
        )


# -----------------------------------------------------------------------------
# 8. RAG-Enriched Event Plan Generation Tests
# -----------------------------------------------------------------------------

def test_generate_event_plan_with_rag_mocked(rag_service: RagService, monkeypatch):
    rag_service.ingest_text(
        text="Seated banquet space: 2.5 sqm per guest. Double-sided buffet for 75+ guests.",
        title="Seated Event Guidelines",
        category="event_planning",
    )

    # Mock LangChain ChatGoogleGenerativeAI
    mock_plan = EventPlanSchema(
        overview=["RAG-grounded anniversary dinner plan."],
        theme="Botanical Elegance",
        concept=["Natural organic styling with lush greenery and warm lighting."],
        palette=[
            PaletteColorSchema(name="Forest Green", hex="#2E5A36"),
            PaletteColorSchema(name="Champagne Gold", hex="#D4AF37"),
        ],
        decoration=["Warm pin-spotting on botanical centerpieces."],
        venue_guidance=["Ensure 2.5 sqm per seated guest per reference standards."],
        catering=["Double-sided buffet service with dedicated vegetarian stations."],
        entertainment=["Acoustic violin duo during dinner service."],
        schedule=["6:00 PM - Arrival", "7:00 PM - Dinner", "9:30 PM - Toast"],
        checklist=["Confirm dietary profiles 2 weeks in advance."],
        invitation="Join us for an elegant evening celebrating Botanical Elegance.",
        cost_estimates={"venue": 25000.0, "catering": 35000.0, "decor": 20000.0},
        saving_tips=["Use seasonal in-season botanical foliage."],
    )

    from langchain_core.runnables import RunnableLambda

    def invoke_mock(inputs):
        return mock_plan

    class MockLLM:
        def with_structured_output(self, schema):
            return RunnableLambda(invoke_mock)

    monkeypatch.setattr("ai.planner.get_gemini_llm", lambda model=None: MockLLM())

    event_payload = {
        "name": "Silver Anniversary",
        "type": "Anniversary",
        "location": "Bangalore",
        "guests": 50,
        "budget": 100000.0,
        "currency": "₹",
    }

    result = generate_event_plan(event_payload, use_rag=True, rag_service=rag_service)
    assert result["theme"] == "Botanical Elegance"
    assert result["source"] == "live"
    assert result["grounded_with_rag"] is True
    assert len(result["rag_sources"]) >= 1


# -----------------------------------------------------------------------------
# 9. FastAPI RAG REST Endpoint Tests
# -----------------------------------------------------------------------------

def test_fastapi_rag_endpoints(temp_chroma_dir: str, monkeypatch, rag_auth_headers):
    mock_emb = DeterministicMockEmbeddings(dimension=EMBEDDING_DIMENSION)
    test_rag_service = RagService(
        persist_directory=temp_chroma_dir,
        collection_name="fastapi_test_col",
        embedding_function=mock_emb,
    )
    monkeypatch.setattr("backend.api.v1.endpoints.rag.default_rag_service", test_rag_service)

    client = TestClient(app)

    # 1. GET /api/rag/status
    res_status = client.get("/api/rag/status")
    assert res_status.status_code == 200
    assert res_status.json()["status"] == "healthy"
    assert res_status.json()["total_chunks"] == 0

    # 2. POST /api/rag/ingest (raw text)
    ingest_payload = {
        "title": "Catering Allergy Guidelines",
        "content": "Allergen control: Separate prep surfaces for nut-free and gluten-free items.",
        "category": "catering",
        "overwrite": False,
    }
    res_ingest = client.post("/api/rag/ingest", json=ingest_payload, headers=rag_auth_headers)
    assert res_ingest.status_code == 200
    data_ingest = res_ingest.json()
    assert data_ingest["status"] == "success"
    assert data_ingest["category"] == "catering"
    doc_id = data_ingest["doc_id"]

    # 3. GET /api/rag/documents
    res_docs = client.get("/api/rag/documents")
    assert res_docs.status_code == 200
    docs = res_docs.json()
    assert len(docs) == 1
    assert docs[0]["doc_id"] == doc_id

    # 4. POST /api/rag/search
    search_payload = {
        "query": "allergy gluten nut free requirements",
        "category": "catering",
        "top_k": 2,
    }
    res_search = client.post("/api/rag/search", json=search_payload)
    assert res_search.status_code == 200
    search_data = res_search.json()
    assert search_data["results_count"] >= 1
    assert "Separate prep surfaces" in search_data["results"][0]["content"]

    # 5. POST /api/rag/upload (multipart file)
    file_bytes = b"Seating layout: 2.5 square meters per banquet guest."
    files = {"file": ("space_layout.txt", file_bytes, "text/plain")}
    res_upload = client.post("/api/rag/upload", files=files, data={"category": "venue_information"}, headers=rag_auth_headers)
    assert res_upload.status_code == 200
    assert res_upload.json()["status"] == "success"

    # Verify document count increased to 2
    res_docs_after = client.get("/api/rag/documents")
    assert len(res_docs_after.json()) == 2

    # 6. DELETE /api/rag/documents/{doc_id}
    res_del = client.delete(f"/api/rag/documents/{doc_id}", headers=rag_auth_headers)
    assert res_del.status_code == 200
    assert res_del.json()["status"] == "success"

    # Verify document count decreased to 1
    res_docs_final = client.get("/api/rag/documents")
    assert len(res_docs_final.json()) == 1


# -----------------------------------------------------------------------------
# 10. DOCX Extraction and Error Handling Tests
# -----------------------------------------------------------------------------

def test_load_document_bytes_docx_success_and_tables():
    import io
    import docx

    doc = docx.Document()
    doc.add_heading("Catering Portion Guidelines", level=1)
    doc.add_paragraph("Buffet lines should accommodate 75 to 100 guests per double-sided station.")

    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Category"
    table.cell(0, 1).text = "Recommendation"
    table.cell(1, 0).text = "Appetizers"
    table.cell(1, 1).text = "6 to 8 bites per guest"

    stream = io.BytesIO()
    doc.save(stream)
    docx_bytes = stream.getvalue()

    chunks = load_document_bytes(docx_bytes, filename="catering_guide.docx", category="catering")
    assert len(chunks) >= 1
    assert chunks[0].metadata["category"] == "catering"
    assert chunks[0].metadata["filename"] == "catering_guide.docx"
    assert "Buffet lines" in chunks[0].page_content
    assert "Appetizers | 6 to 8 bites per guest" in chunks[0].page_content


def test_load_document_bytes_docx_empty():
    import io
    import docx

    doc = docx.Document()
    stream = io.BytesIO()
    doc.save(stream)
    empty_bytes = stream.getvalue()

    chunks = load_document_bytes(empty_bytes, filename="empty.docx", category="event_planning")
    assert chunks == []


def test_load_document_bytes_docx_corrupted():
    corrupted_bytes = b"Not a valid zip or docx file content."
    with pytest.raises(ValueError, match="Invalid or corrupted DOCX document"):
        load_document_bytes(corrupted_bytes, filename="corrupted.docx", category="event_planning")


# -----------------------------------------------------------------------------
# 11. Mock vs Production Embedding Isolation Tests
# -----------------------------------------------------------------------------

def test_embedding_mock_vs_real_isolation_enforcement(temp_chroma_dir: str):
    client = get_chroma_client(temp_chroma_dir)

    # Initialize collection with mock embeddings (is_mock=True)
    get_or_create_collection(
        client=client,
        collection_name="isolation_test_col",
        embedding_model="mock-model",
        dimension=EMBEDDING_DIMENSION,
        is_mock=True,
    )

    # Attempting to access the same collection with live embeddings (is_mock=False) must be blocked
    with pytest.raises(ValueError, match="embedding type conflict"):
        get_or_create_collection(
            client=client,
            collection_name="isolation_test_col",
            embedding_model="live-gemini-model",
            dimension=EMBEDDING_DIMENSION,
            is_mock=False,
        )


# -----------------------------------------------------------------------------
# 12. Security: Path Traversal & Size Limit Tests
# -----------------------------------------------------------------------------

def test_filename_path_traversal_sanitization():
    raw_content = b"Content from file with traversal attempt."
    chunks = load_document_bytes(
        raw_content,
        filename="../../malicious/etc/secret.txt",
        category="event_planning",
    )
    assert len(chunks) >= 1
    assert chunks[0].metadata["filename"] == "secret.txt"
    assert "/" not in chunks[0].metadata["filename"]
    assert "\\" not in chunks[0].metadata["filename"]


def test_fastapi_upload_docx_and_validation(temp_chroma_dir: str, monkeypatch, rag_auth_headers):
    import io
    import docx

    mock_emb = DeterministicMockEmbeddings(dimension=EMBEDDING_DIMENSION)
    test_rag_service = RagService(
        persist_directory=temp_chroma_dir,
        collection_name="upload_security_col",
        embedding_function=mock_emb,
    )
    monkeypatch.setattr("backend.api.v1.endpoints.rag.default_rag_service", test_rag_service)

    client = TestClient(app)

    # 1. Valid DOCX file upload
    doc = docx.Document()
    doc.add_paragraph("Acoustic treatment for wedding ballrooms.")
    stream = io.BytesIO()
    doc.save(stream)
    docx_bytes = stream.getvalue()

    files = {"file": ("ballroom_acoustics.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
    res_docx = client.post("/api/rag/upload", files=files, data={"category": "venue_information"}, headers=rag_auth_headers)
    assert res_docx.status_code == 200
    assert res_docx.json()["status"] == "success"
    assert res_docx.json()["filename"] == "ballroom_acoustics.docx"

    # 2. Unsupported file extension rejection
    files_bad_ext = {"file": ("payload.exe", b"MZExecutableBinary", "application/octet-stream")}
    res_bad = client.post("/api/rag/upload", files=files_bad_ext, data={"category": "event_planning"}, headers=rag_auth_headers)
    assert res_bad.status_code == 400
    assert "Unsupported file format" in res_bad.json()["detail"]


# -----------------------------------------------------------------------------
# 13. RAG Disabled Verification (use_rag=False)
# -----------------------------------------------------------------------------

def test_generate_event_plan_with_rag_disabled(rag_service: RagService, monkeypatch):
    mock_plan = EventPlanSchema(
        overview=["Event plan generated without RAG."],
        theme="Modern Minimalist",
        concept=["Clean lines, neutral tones, focus on guest connection."],
        palette=[
            PaletteColorSchema(name="Charcoal", hex="#333333"),
            PaletteColorSchema(name="Pure White", hex="#FFFFFF"),
        ],
        decoration=["Minimalist white florals and geometric candle holders."],
        venue_guidance=["Modern studio space with ample natural light."],
        catering=["Artisan plated dinner."],
        entertainment=["Curated jazz playlist."],
        schedule=["7:00 PM - Welcome drinks", "8:00 PM - Dinner"],
        checklist=["Finalize RSVP list."],
        invitation="Join us for a modern evening.",
        cost_estimates={"venue": 20000.0, "catering": 30000.0},
        saving_tips=["Limit table props to focus on sleek tableware."],
    )

    from langchain_core.runnables import RunnableLambda

    def invoke_mock(prompt_value):
        # Verify that RAG was bypassed
        prompt_text = str(prompt_value)
        assert "STATUS: NO_DOCUMENTS_FOUND" in prompt_text
        return mock_plan

    class MockLLM:
        def with_structured_output(self, schema):
            return RunnableLambda(invoke_mock)

    monkeypatch.setattr("ai.planner.get_gemini_llm", lambda model=None: MockLLM())

    event_payload = {
        "name": "Minimalist Dinner",
        "type": "Dinner",
        "location": "Delhi",
        "guests": 30,
        "budget": 60000.0,
        "currency": "₹",
    }

    result = generate_event_plan(event_payload, use_rag=False, rag_service=rag_service)
    assert result["theme"] == "Modern Minimalist"
    assert result["source"] == "live"
    assert result["grounded_with_rag"] is False
    assert result["rag_sources"] == []

