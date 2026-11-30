from collections.abc import Iterator
from contextlib import contextmanager

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api.routes import health as health_module
from app.main import app

client = TestClient(app)


class _FakeConnection:
    def execute(self, _statement: object) -> None:
        return None


class _FakeEngine:
    @contextmanager
    def connect(self) -> Iterator[_FakeConnection]:
        yield _FakeConnection()


class _FailingEngine:
    def connect(self) -> None:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


def test_health_returns_ok() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_db_returns_connected(monkeypatch) -> None:
    monkeypatch.setattr(health_module, "engine", _FakeEngine())

    response = client.get("/health/db")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_health_db_returns_503_when_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(health_module, "engine", _FailingEngine())

    response = client.get("/health/db")

    assert response.status_code == 503
    assert response.json() == {"detail": "database unavailable"}
