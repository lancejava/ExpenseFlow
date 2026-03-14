from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.helpers import register_user


@pytest.fixture
def app(monkeypatch: pytest.MonkeyPatch, tmp_path) -> Iterator:
    monkeypatch.setenv(
        "EXPENSE_MANAGER_DATABASE_URL",
        f"sqlite+pysqlite:///{tmp_path / 'expense-manager.db'}",
    )
    monkeypatch.setenv("EXPENSE_MANAGER_LOCAL_STORAGE_PATH", str(tmp_path / "storage"))
    monkeypatch.setenv("EXPENSE_MANAGER_DATA_STORE_PATH", str(tmp_path / "store.json"))
    yield create_app()


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def authenticated_client(client: TestClient) -> TestClient:
    register_user(client)
    return client
