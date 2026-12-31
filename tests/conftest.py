import pytest
from fastapi.testclient import TestClient

from specora.api import routes
from specora.services.repository import MemoryRepository


@pytest.fixture
def repo(monkeypatch):
    value = MemoryRepository()
    monkeypatch.setattr(routes, "repository", lambda: value)
    return value


@pytest.fixture
def client(repo):
    return TestClient(routes.api)
