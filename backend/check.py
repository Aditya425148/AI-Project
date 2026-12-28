"""Redacted setup check. Never connects to a model provider."""

import shutil
import sys
from importlib.util import find_spec
from pathlib import Path

print("Python", sys.version.split()[0], "Node", shutil.which("node"))
required = [
    "fastapi",
    "pydantic",
    "argon2",
    "cryptography",
    "pypdfium2",
    "reportlab",
    "rapidocr_onnxruntime",
    "espeakng_loader",
    "av",
    "faster_whisper",
]
for name in required:
    print(name, "installed" if find_spec(name) else "missing")
from app.gateway import MODELS, configured, ollama
from app.media import model_path

print(
    "Speech weights",
    "installed" if Path(model_path()).exists() else "check cache or download first",
)
print("Ollama", "configured" if ollama() else "disabled")
for p in MODELS:
    print(p, configured(p))
print("No account billing information was queried.")
