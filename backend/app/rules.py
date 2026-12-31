import hashlib
import json
import re
from datetime import date
from graphlib import CycleError, TopologicalSorter

from .store import ROOT, db, fail, rows

SOURCES = json.loads((ROOT / "sources.json").read_text())
for source in SOURCES.values():
    source["checksum"] = hashlib.sha256(source["excerpt"].encode()).hexdigest()
NUMERIC = {
    "investment",
    "turnover",
    "profit",
    "forecast",
    "employees",
    "income",
    "capacity",
}
FIELDS = sorted(
    {k for s in SOURCES.values() for k in s["fields"]}
    | NUMERIC
    | {"name", "additional_address", "additional_city", "additional_state", "forecast_period", "capacity_unit", "occupancy"}
)


def validate(f):
    if not isinstance(f, dict) or set(f) - set(FIELDS):
        fail("invalid_fields")
    clean = {}
    for k, v in f.items():
        if isinstance(v, bool) or not isinstance(v, (str, int)):
            fail("invalid_value")
        v = str(v).strip()
        if not v or len(v) > 180 or "\n" in v:
            fail("invalid_value")
        if k in NUMERIC:
            if not re.fullmatch(r"[0-9]{1,15}", v):
                fail("expected_whole_units")
            v = int(v)
        clean[k] = v
    return clean


def retrieve(agent, f, day=None):
    day = day or date.today().isoformat()
    region = f.get("state") or f.get("city", "")
    with db() as d:
        found = rows(
            d,
            "select meta from knowledge where code=? and (json_extract(meta,'$.jurisdiction')='IN' or lower(json_extract(meta,'$.jurisdiction'))=lower(?)) and coalesce(json_extract(meta,'$.effective'),'')<=? and json_extract(meta,'$.review_until')>=? and json_extract(meta,'$.approved')=1 order by json_extract(meta,'$.effective') desc",
            agent,
            region,
            day,
            day,
        )
        if not found:
            return
        best = json.loads(found[0]["meta"])
        if any(
            json.loads(r["meta"])["effective"] == best["effective"]
            and json.loads(r["meta"])["checksum"] != best["checksum"]
            for r in found
        ):
            return
        if best == SOURCES[agent]:
            return best


def search(query, f):
    terms = re.findall(r"[a-z0-9]{3,}", query.lower())[:10]
    if not terms:
        return []
    with db() as d:
        matches = rows(
            d,
            "select code from knowledge where knowledge match ? order by rank",
            " OR ".join('"' + t + '"' for t in terms),
        )
    return [
        r["code"] for r in matches if r["code"] in SOURCES and retrieve(r["code"], f)
    ]


def screen(agent, f, hi=False, day=None, lookup=None):
    s = (lookup or retrieve)(agent, f, day)
    missing = [k for k in SOURCES[agent]["fields"] if k not in f]
    status = "conditional"
    kind = "conditional"

    def say(a, b):
        return b if hi else a

    if not s:
        message = say(
            "No reviewed rule here. Verify jurisdiction and current rules with the authority.",
            "Yahan ka rule verify nahi hua. Local authority se area aur current rule check karein.",
        )
        status = "unresolved"
    elif agent == "FSSAIAgent":
        kind = "mandatory"
        if f.get("activity") not in ("food", "bakery", "restaurant", "catering", "cafe", "confectionery"):
            message = say(
                "Confirm food activity before using FoSCoS.",
                "FoSCoS se pehle food activity confirm karein.",
            )
            status = "unresolved"
        else:
            message = say(
                "Check food registration or licensing on FoSCoS. Prepare activity and premises details.",
                "FoSCoS par food registration ya licence check karein. Activity aur premises ki details taiyar rakhein.",
            )
            if "turnover" in f and "period" in f:
                a, b = s["limits"]
                band = (
                    "Registration"
                    if f["turnover"] <= a
                    else "State License"
                    if f["turnover"] <= b
                    else "Central License"
                )
                message += (
                    say(" Turnover screen only — ", " Sirf turnover ke hisaab se ")
                    + band
                    + say(
                        ". Verify special categories.",
                        ". Special category bhi check karein.",
                    )
                )
    elif agent == "MSMEUdyamAgent":
        kind = "optional"
        a, b = s["limits"]
        micro = not missing and f["investment"] <= a and f["turnover"] <= b
        message = say(
            "Optional Udyam check. Use plant/equipment investment and actual turnover for the financial year. Start with self-declaration.",
            "Udyam ka optional check hai. Plant aur equipment ka investment aur financial year ka actual turnover dekhein. Self-declaration se shuru karein.",
        )
        if not missing:
            message += say(
                " Micro limits met." if micro else " Outside micro limits.",
                " Micro limits ke andar hai."
                if micro
                else " Micro limits se bahar hai.",
            )
    elif agent == "GSTAgent":
        message = say(
            "For a normal GST registration draft, identify the principal place of business and its proof. Liability needs a separate check.",
            "Normal GST draft ke liye main business address aur uska proof dekhein. Liability alag check hogi.",
        )
    elif agent == "MunicipalAgent":
        if (
            f.get("authority", "").lower() != "mcd"
            or f.get("city", "").lower() != "delhi"
        ):
            status = "unresolved"
        message = say(
            "Check the MCD health trade application for a Delhi food premises. Confirm MCD boundaries.",
            "Delhi food premises ke liye MCD area aur health trade application check karein.",
        )
    elif agent == "LabourAgent":
        hits = "employees" in f and f["employees"] >= s["limits"][0]
        message = say(
            "EPF headcount screen reached. Review employee coverage."
            if hits
            else "Check employee count for EPF. Prior coverage and exceptions need review.",
            "EPF headcount limit poori hui. Employee coverage check karein."
            if hits
            else "EPF ke liye employees ki ginti aur pehle ki coverage check karein.",
        )
    elif agent == "EnvironmentAgent":
        message = say(
            "For confirmed Delhi White category units check the DPCC undertaking and consent exemption. Recheck process changes.",
            "Delhi ki confirmed White category ke liye DPCC undertaking aur consent chhoot check karein. Process badle to dobara dekhein.",
        )
        if f.get("category", "").lower() != "white":
            status = "unresolved"
    elif agent == "DGFTAgent":
        message = say(
            "Goods trade needs IEC unless exempt. For service exports check FTP benefit conditions.",
            "Goods import ya export ke liye chhoot na ho to IEC chahiye. Service export ke FTP benefits alag check karein.",
        )
        if f.get("supplies") == "goods" and f.get("exemption") == "no":
            kind = "mandatory"
            status = "applicable"
    else:
        kind = "optional"
        message = say(
            "Optional DPIIT recognition screen. Check innovation or scalability, entity and reconstruction history. Possible IP facilitation, no guaranteed benefits.",
            "DPIIT recognition optional hai. Innovation ya scalability, entity aur formation history check karein. IP support mil sakta hai, guarantee nahi.",
        )
        if f.get("formation") == "reconstruction":
            status = "inapplicable"
    if missing:
        status = "unresolved"
    return {
        "agent": agent,
        "status": status,
        "kind": kind,
        "message": message,
        "missing": missing,
        "source": s,
        "rule": s["version"] if s else None,
    }


def departments(f):
    found = []
    if f.get("activity") in ("food", "restaurant", "bakery", "catering", "cafe", "confectionery"):
        found += ["FSSAIAgent", "MunicipalAgent"]
    if "employees" in f:
        found.append("LabourAgent")
    if "trade" in f:
        found.append("DGFTAgent")
    if "process" in f or f.get("activity") == "manufacturing":
        found.append("EnvironmentAgent")
    if "innovation" in f:
        found.append("StartupIndiaAgent")
    if "supplies" in f or "channel" in f:
        found.append("GSTAgent")
    if f:
        found.append("MSMEUdyamAgent")
    return list(dict.fromkeys(found))


def dependency_plan(changes):
    edges = {a: s["fields"] for a, s in SOURCES.items()}
    edges.update(
        evidence=["address", "occupancy", "city", "state", "additional_city", "additional_address", "additional_state"],
        draft=["evidence", "name", "address", "activity", "premises", *SOURCES],
        audit=["draft"],
        alerts=["audit"],
    )
    dirty = set(changes)
    ordered = []
    missing = sorted(dirty - {field for fields in edges.values() for field in fields})
    try:
        order = list(TopologicalSorter(edges).static_order())
    except CycleError as exc:
        return {"affected": list(edges), "cycle": exc.args[1], "unmapped": missing}
    for k in order:
        if k in dirty or dirty.intersection(edges.get(k, [])):
            dirty.add(k)
            ordered.append(k)
    return {"affected": list(edges) if missing else ordered, "cycle": [], "unmapped": missing}


def graph(changes):
    return dependency_plan(changes)["affected"]
