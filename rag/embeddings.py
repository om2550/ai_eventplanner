"""Google Gemini Embeddings integration and deterministic offline mock embeddings."""
import hashlib
import logging
import os
from typing import List, Optional

from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from config import GEMINI_API_KEY
from rag.config import GEMINI_EMBEDDING_MODEL, EMBEDDING_DIMENSION, MOCK_EMBEDDING_MODEL_NAME

logger = logging.getLogger(__name__)


class DeterministicMockEmbeddings(Embeddings):
    """Deterministic, offline embeddings generator for automated tests and demo mode.

    Generates reproducible unit-normalized vectors based on MD5/SHA256 digests of the input string.
    Does not require network access or an API key.
    """

    def __init__(self, dimension: int = EMBEDDING_DIMENSION):
        self.dimension = dimension
        self.model = MOCK_EMBEDDING_MODEL_NAME
        self.is_mock = True

    def _embed_string(self, text: str) -> List[float]:
        # Generate pseudo-random deterministic floats between -1.0 and 1.0 from hashes
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        vector = []
        for i in range(self.dimension):
            byte_val = digest[i % len(digest)]
            # Add index seed variation
            seed = (byte_val * 31 + i * 17) % 256
            val = (seed / 127.5) - 1.0
            vector.append(val)

        # Normalize vector to unit length
        norm = sum(x * x for x in vector) ** 0.5
        if norm > 0:
            vector = [x / norm for x in vector]
        return vector

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._embed_string(t) for t in texts]

    def embed_query(self, text: str) -> List[float]:
        return self._embed_string(text)


def is_embedding_mock(emb: Optional[Embeddings]) -> bool:
    """Return True if the embedding instance is an offline mock."""
    if emb is None:
        return False
    return isinstance(emb, DeterministicMockEmbeddings) or getattr(emb, "is_mock", False) is True


def is_live_embedding_available() -> bool:
    """Return True if a valid Gemini API key is configured and not running in test mode."""
    if os.getenv("TESTING") == "1":
        return False
    return bool(GEMINI_API_KEY)


def get_embedding_function(
    model: Optional[str] = None,
    use_mock: bool = False,
) -> Embeddings:
    """Return an Embeddings instance.

    Uses DeterministicMockEmbeddings during test runs (TESTING=1), offline demo mode, or when requested.
    Uses GoogleGenerativeAIEmbeddings when live GEMINI_API_KEY is available.
    """
    if use_mock or os.getenv("TESTING") == "1":
        return DeterministicMockEmbeddings(dimension=EMBEDDING_DIMENSION)

    if GEMINI_API_KEY:
        target_model = model or GEMINI_EMBEDDING_MODEL
        logger.info("Configuring live GoogleGenerativeAIEmbeddings with model: %s", target_model)
        return GoogleGenerativeAIEmbeddings(
            model=target_model,
            google_api_key=GEMINI_API_KEY,
        )

    logger.warning("GEMINI_API_KEY not configured. Falling back to DeterministicMockEmbeddings.")
    return DeterministicMockEmbeddings(dimension=EMBEDDING_DIMENSION)
