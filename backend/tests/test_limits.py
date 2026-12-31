import json

import httpx
import pytest
from app.ingest import stage
from test_app import cloud, confirm, put, readiness, send

from app import gateway, rules, store, workflow


def test_offline_and_budget(monkeypatch):
    calls = []

    def response(req):
        calls.append(req)
        return httpx.Response(429, headers={"Retry-After": "30"})

    model = gateway.Gateway(httpx.MockTransport(response))
    assert model.choose("GSTAgent", ["period"], "retail")[1] == "local"
    cloud(monkeypatch)
    monkeypatch.delenv("GEMINI_API_KEY")
    assert model.choose("GSTAgent", ["period"], "retail")[1] == "unavailable"
    monkeypatch.setenv("GEMINI_API_KEY", "unused")
    monkeypatch.setenv("MAX_CLOUD_CALLS_PER_TURN", "1")
    model = gateway.Gateway(httpx.MockTransport(response))
    assert model.choose("GSTAgent", ["period"], "retail")[1] == "budget_local"
    assert not calls
    assert (
        model.choose("MasterMediatorAgent", ["period"], "retail", True)[1]
        == "quota_limited"
    )
    assert len(calls) == 1


def test_outages(c, monkeypatch):
    cloud(monkeypatch)
    called = []

    def handler(req):
        called.append(req.url.host)
        assert b"PrivateCompany" not in req.content
        return httpx.Response(429 if "google" in req.url.host else 503)

    monkeypatch.setattr(
        workflow, "Gateway", lambda: gateway.Gateway(httpx.MockTransport(handler))
    )
    r = send(
        c,
        "I run a bakery called PrivateCompany in Meerut. What registration do I need?",
    )["result"]
    assert r["mode"] == "limited local" and "FoSCoS" in r["answer"]
    assert "Some model steps were unavailable" not in r["answer"]
    assert gateway.state("gemini") == "quota_limited"
    assert gateway.state("groq") == "unavailable"
    assert len(called) <= 5


def test_local_model(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "demo")
    monkeypatch.setenv("OLLAMA_BASE_URL", "https://example.org")
    assert not gateway.ollama()
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    transport = httpx.MockTransport(
        lambda r: httpx.Response(200, json={"response": '{"field":"address"}'})
    )
    assert gateway.Gateway(transport).choose("GSTAgent", ["address"], "bakery") == (
        "address",
        "ollama",
    )


def test_expiry_and_replacement(c):
    confirm(c, 0, {"address": "Shop 21", "occupancy": "rented", "city": "Meerut"})
    doc = put(c)
    path = "/api/evidence/" + doc["id"]
    assert c.patch(path, json={"name": "First", "scope": "premises"}).status_code == 200
    assert readiness(c)["draft"]["evidence"]
    confirm(c, 1, {"city": "Noida"})
    assert not readiness(c)["draft"]["evidence"]
    r = c.patch(
        path, json={"name": "Expired", "scope": "premises", "expires": "2000-01-01"}
    )
    assert r.status_code == 200
    assert not c.get("/api/evidence").json()
    assert c.get(path + "?revision=3").status_code == 403
    store.tick()
    with store.db() as d:
        assert d.execute("select count(*) from files").fetchone()[0] == 0


def test_resume_and_consent(c):
    first = send(c, "I run a bakery in Meerut. My turnover is 10 lakh for FY 2025-26.")
    p = first["result"]["proposal"]
    assert p["changes"]["turnover"] == 1000000
    c.delete("/api/proposals/" + p["id"])
    assert not send(c, "hello", first["conversation"])["result"]["proposal"]
    assert not send(c, "My friend wants to export goods")["result"]["proposal"]
    assert not send(c, "Turnover 12 lakh", agent="RegulatoryDigitalTwinAgent")[
        "result"
    ]["proposal"]
    assert not c.get("/api/session").json()["snapshot"]["version"]


def test_public_staging(tmp_path):
    raw = tmp_path / "source.txt"
    raw.write_text("Test fixture")
    with pytest.raises(ValueError):
        stage("GSTAgent", "https://example.org/", "test", "1", raw)
    path = stage("GSTAgent", rules.SOURCES["GSTAgent"]["url"], "test", "1", raw)
    assert not json.loads(path.read_text())["approved"]
    assert "GSTAgent" in rules.search("Principal", {})
