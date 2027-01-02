"""Manage only a separate fictional workspace with the services stopped."""

import argparse
import os
import secrets
import uuid
from pathlib import Path

root = Path.home() / ".samvay-demo"
os.environ.update(SAMVAY_HOME=str(root), SAMVAY_MODE="local", OLLAMA_MODEL="")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("action", choices=["seed", "reset"])
args = parser.parse_args()
if root.is_symlink() or root.resolve() != Path.home().resolve() / ".samvay-demo":
    raise SystemExit("Unexpected demo path")
if args.action == "reset":
    if not (root / "demo.marker").exists():
        raise SystemExit("No seeded demo found")
    root.rename(root.with_name(".samvay-demo-archive-" + uuid.uuid4().hex))
    print("Demo archived. Run seed for a fresh demo.")
else:
    if (root / "workspace.db").exists():
        raise SystemExit("Demo exists already. Use a separate empty workspace.")
    from app.main import app
    from fastapi.testclient import TestClient
    from reportlab.pdfgen.canvas import Canvas

    with TestClient(app, headers={"x-samvay": "1"}) as c:
        secret = secrets.token_urlsafe(14)
        c.post(
            "/api/session", json={"login": "demo", "password": secret, "register": True}
        ).raise_for_status()
        (root / "demo.marker").touch()
        out = Canvas(str(root / "fictional-rent.pdf"))
        out.drawString(40, 740, "Rent Agreement - fictional training fixture only")
        out.drawString(40, 700, "Tenant: BakeHouse")
        out.drawString(40, 660, "Shop 21, Meerut")
        out.save()
        print("Demo account: demo /", secret)
        print("Fictional evidence:", root / "fictional-rent.pdf")
