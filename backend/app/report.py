"""Local review pack with page labels, ordered actions and source locators."""

import io
import textwrap
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


def render(data):
    font = next(
        (
            str(p)
            for p in (
                Path("C:/Windows/Fonts/arial.ttf"),
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            )
            if p.exists()
        ),
        "Vera.ttf",
    )
    pdfmetrics.registerFont(TTFont("Local", font))
    out = io.BytesIO()
    c = Canvas(out, pagesize=(595, 842))
    c.setTitle("SAMVAY AI | Mock readiness pack")

    def page():
        c.setFillColorRGB(0.38, 0.16, 0.22)
        c.rect(0, 779, 595, 63, fill=1, stroke=0)
        c.setFillColorRGB(1, 1, 1)
        c.setFont("Local", 14)
        c.drawString(40, 802, "SAMVAY AI    /    MOCK - NOT FILED")
        c.setFillColorRGB(0.25, 0.25, 0.25)
        c.setFont("Local", 9)
        c.drawString(
            40, 28, "For review only    /    " + data["audit"]["status"].upper()
        )
        c.drawRightString(555, 28, str(c.getPageNumber()))
        return 747

    y = page()

    def line(t, heading=False):
        nonlocal y
        if heading:
            y -= 11
        for part in textwrap.wrap(str(t), 68 if heading else 88):
            if y < (90 if heading else 52):
                c.showPage()
                y = page()
            c.setFont("Local", 13 if heading else 10)
            c.drawString(40, y, part)
            y -= 21 if heading else 15

    def fields(values):
        for k, v in values.items():
            line(k.replace("_", " ").title() + "    /    " + str(v))

    snap = data["snapshot"]
    draft = data["draft"]
    line("Readiness review    /    Business version " + str(snap["version"]), True)
    fields(snap["facts"])
    line("Independent audit    /    " + data["audit"]["status"], True)
    for b in data["audit"]["blockers"]:
        line("Review    /    " + b)
    for p in data["audit"]["passed"]:
        line("Checked    /    " + p)
    line("Ordered action plan", True)
    for i, r in enumerate(data["plan"]["items"], 1):
        line(f"{i}.  {r['agent']}    /    {r['kind']}    /    {r['status']}", True)
        line(r["message"])
        if r["missing"]:
            line("Still needed    /    " + ", ".join(r["missing"]))
        if s := r["source"]:
            line(s["authority"] + "    /    " + s["section"] + "    /    " + r["rule"])
            line(s["excerpt"])
            line(s["url"])
    line("Mock premises draft    /    no submission", True)
    for k, v in draft["fields"].items():
        line(f"{k}    /    {v}    /    {draft['provenance'][k]}")
    line("Missing    /    " + (", ".join(draft["missing"]) or "none"))
    line("Evidence index    /    consistency only", True)
    for item in data["evidence"]["reused"]:
        line(item["name"] + "    /    pages " + ", ".join(map(str, item["pages"])))
    for item in data["evidence"]["blocked"]:
        line("Excluded    /    " + ", ".join(item["reasons"]))
    if data["scenarios"]:
        line("Isolated scenarios", True)
    for s in data["scenarios"]:
        line("Compared with v" + str(s["version"]))
        fields(s["changes"])
        for k in ["new", "removed", "changed", "unresolved"]:
            line(k.title() + "    /    " + (", ".join(s[k]) or "none"))
    c.save()
    return out.getvalue()
