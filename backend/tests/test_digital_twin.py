import uuid

import pytest

from app import rules
from test_app import confirm, put, send


@pytest.fixture
def bakery(c):
    assert confirm(c, 0, {"name": "Sunrise", "city": "Meerut", "state": "Uttar Pradesh",
                         "activity": "bakery", "address": "Shop 21", "premises": "commercial",
                         "turnover": 1500000, "period": "FY 2025-26", "employees": 5}).is_success
    return c.get("/api/session").json()["business"]


def create(c, changes, v=1):
    res = c.post("/api/scenarios", json={"version": v, "changes": changes})
    assert res.is_success, res.text
    return res.json()


def test_branch_from_chat_and_revalidation(c, bakery):
    evidence = put(c)
    assert c.patch("/api/evidence/" + evidence["id"], json={"name": "lease", "scope": "premises"}).is_success
    turn = send(c, "Agar main Noida mein bhi ek branch kholun toh kya badlega?")
    data = turn["result"]["artifacts"]["RegulatoryDigitalTwinAgent"]
    assert data["left"]["evidence"][0]["id"] == evidence["id"]
    assert data["right"]["primary"]["city"] == "Meerut"
    assert data["scenario"]["city"] == "Noida" and "address" not in data["scenario"]
    assert "premises evidence" in data["right"]["gaps"] and not data["evidence"]
    assert data["draft_changes"]["address"] == ["Shop 21", None]
    assert "Noida" in turn["result"]["answer"]
    path = "/api/scenarios/" + data["id"]
    assert c.get(path + "/compare").json()["left"]["evidence"]
    assert c.get("/api/session").json()["snapshot"]["version"] == 1
    confirm(c, 1, {"employees": 7})
    preview = c.get(path + "/preview").json()
    assert preview["version"] == 2 and preview["scenario"]["employees"] == 7
    body = {"key": uuid.uuid4().hex, "version": 2, "changes": data["changes"],
            "reason": "adoption", "scenario_id": data["id"], "preview": preview["preview"]}
    url = "/api/businesses/" + bakery + "/confirm"
    assert c.post(url, json=body | {"changes": {"city": "Delhi"}}).status_code == 409
    assert c.delete("/api/evidence/" + evidence["id"]).is_success
    assert not c.get(path + "/compare").json()["left"]["evidence"]
    assert c.post(url, json=body).status_code == 409
    body["preview"] = c.get(path + "/preview").json()["preview"]
    adopted = c.post(url, json=body).json()["facts"]
    assert adopted["city"] == "Meerut" and adopted["additional_city"] == "Noida"
    assert adopted["employees"] == 7 and adopted["address"] == "Shop 21"
    outlets = c.get("/api/session").json()["outlets"]
    assert outlets[0]["facts"]["city"] == "Noida"
    assert outlets[0]["scenario_id"] == data["id"]


def test_chat_simulation_preserves_pending_question(c):
    first = send(c, "I want to open a bakery in Meerut")
    cid = first["conversation"]
    assert first["result"]["pending"] == "preparation"
    simulated = send(c, "Agar 12 employees ho jaayein?", cid)["result"]
    assert simulated["pending"] == "preparation"
    assert simulated["artifacts"]["RegulatoryDigitalTwinAgent"]["changes"] == {"employees": 12}
    assert simulated["proposal"] is None
    reply = send(c, "I bake", cid)["result"]
    assert reply["pending"] == "premises"


def test_chat_turnover_and_period_guard(c, bakery):
    turn = send(c, "What if my turnover rises from INR 15 lakh to 50 lakh?")
    saved = turn["result"]["artifacts"]["RegulatoryDigitalTwinAgent"]
    assert saved["difference"]["turnover"] == [1500000, 5000000]
    confirm(c, 1, {"period": "FY 2026-27"})
    assert c.get("/api/scenarios/" + saved["id"] + "/preview").status_code == 409


def test_time_machine(c, bakery):
    sales = create(c, {"turnover": 5000000})
    staff = create(c, {"employees": 12})
    assert sales["baseline"]["period"] == sales["scenario"]["period"]
    assert sales["right"]["assumptions"] == {"turnover": 5000000}
    assert [x["rule"] for x in sales["before"]] == [x["rule"] for x in sales["after"]]
    def compare(left, right):
        return c.post("/api/scenarios/compare", json={"left": left, "right": right})
    result = compare(sales["id"], staff["id"]).json()
    assert result["difference"] == {"employees": [5, 12], "turnover": [5000000, 1500000]}
    assert c.get("/api/session").json()["snapshot"]["facts"]["employees"] == 5
    assert confirm(c, 1, {"address": "Shop 24"}).is_success
    assert compare(1, 2).json()["draft_changes"] == {"address": ["Shop 21", "Shop 24"]}
    assert c.delete("/api/scenarios/" + sales["id"]).is_success
    assert compare(sales["id"], 2).status_code == 403
    assert c.get("/api/session").json()["snapshot"]["version"] == 2


def test_capacity_and_reporting_year(c, bakery):
    for changes in [{"capacity": 120}, {"capacity_unit": "kg/day"},
                    {"turnover": 5000000, "period": "FY 2026-27"}]:
        assert c.post("/api/scenarios", json={"version": 1, "changes": changes}).status_code == 422
    first = send(c, "What if production capacity increases?")
    assert first["result"]["pending"] == "twin_capacity"
    assert not c.get("/api/scenarios").json()
    reply = send(c, "100 kg/day", first["conversation"])
    result = reply["result"]["artifacts"]["RegulatoryDigitalTwinAgent"]
    assert result["changes"] == {"capacity": 100, "capacity_unit": "kg/day"}
    assert result["dependencies"]["unmapped"]
    assert result["warnings"] and result["before"]
    assert "capacity" not in c.get("/api/session").json()["snapshot"]["facts"]


def test_cycle_flag(monkeypatch):
    monkeypatch.setitem(rules.SOURCES["GSTAgent"], "fields", ["audit"])
    assert rules.dependency_plan(["address"])["cycle"]
