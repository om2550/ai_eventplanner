"""Global pytest fixtures and environment configuration."""
import os
import pytest

# Ensure all tests run offline with deterministic mock embeddings and isolated test stores
os.environ["TESTING"] = "1"
