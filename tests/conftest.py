"""
Pytest fixtures and configuration.
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.data_store import reset_store


@pytest.fixture(autouse=True)
def reset_data_before_each_test():
    """Reset data store before each test to ensure independence."""
    reset_store()
    yield
    # Could also reset after, but before is sufficient


@pytest.fixture
def client():
    """FastAPI test client."""
    return TestClient(app)
