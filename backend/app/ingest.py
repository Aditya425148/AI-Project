"""Stage a public source for review. Never accepts private evidence or changes approved rules."""

import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import httpx

from . import store
from .rules import SOURCES
from .store import uid


def stage(agent, url, title, section, local=None):
    template = SOURCES[agent]
    parsed = urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname != urlparse(template["url"]).hostname
        or parsed.port not in (None, 443)
        or parsed.username
        or parsed.password
    ):
        raise ValueError("Use an approved official HTTPS host")
    if local:
        if Path(local).stat().st_size > 8_000_000:
            raise ValueError("File too large")
        raw = Path(local).read_bytes()
    else:
        raw = bytearray()
        with httpx.stream(
            "GET", url, timeout=15, follow_redirects=False, trust_env=False
        ) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                raw.extend(chunk)
                if len(raw) > 8_000_000:
                    raise ValueError("File too large")
        raw = bytes(raw)
    if raw.startswith(b"%PDF-"):
        import pypdfium2

        pdf = pypdfium2.PdfDocument(raw)
        if len(pdf) > 200:
            raise ValueError("Split the public PDF")
        pages = [p.get_textpage().get_text_range()[:30000] for p in pdf]
    else:
        pages = [re.sub("<[^>]+>", " ", raw.decode("utf-8"))]
    dest = store.HOME / "review"
    dest.mkdir(exist_ok=True, parents=True)
    path = dest / (uid() + ".json")
    item = {
        "authority": template["authority"],
        "url": url,
        "title": title,
        "section": section,
        "jurisdiction": template["jurisdiction"],
        "pages": {i + 1: p for i, p in enumerate(pages)},
        "retrieved": date.today().isoformat(),
        "effective": None,
        "review_until": None,
        "approved": False,
        "notes": "Awaiting manual legal and scope review",
        "version": uid(),
        "checksum": hashlib.sha256(raw).hexdigest(),
    }
    path.write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("agent", choices=SOURCES)
    for name in ("url", "title", "section", "local"):
        cli.add_argument("--" + name, required=name != "local")
    print(stage(**vars(cli.parse_args())))
