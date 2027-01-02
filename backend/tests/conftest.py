import pytest
from app.main import app
from fastapi.testclient import TestClient

from app import store


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "HOME", tmp_path)
    monkeypatch.setenv("SAMVAY_MODE", "local")
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    store.init()


def login(c, name="demo"):
    r = c.post(
        "/api/session",
        json={"register": True, "login": name, "password": "demo-secret-123"},
    )
    assert r.status_code == 200, r.text
    return r.json()["business"]


@pytest.fixture
def c():
    with TestClient(app, headers={"X-Samvay": "1"}) as client:
        login(client)
        yield client
