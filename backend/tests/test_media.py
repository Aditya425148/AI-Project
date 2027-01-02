import io
import os
import wave

import pytest
from fastapi import HTTPException

from app import media


def test_silent():
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        w.writeframes(bytes(32000))
    for raw, code in [(buf.getvalue(), "silent_audio"), (b"bad", "unsupported_codec")]:
        with pytest.raises(HTTPException) as e:
            media.transcribe(raw)
        assert e.value.detail == code


def test_scan():
    from pathlib import Path

    from PIL import Image, ImageDraw, ImageFont
    from reportlab import __file__ as report

    font = Path(report).parent / "fonts" / "Vera.ttf"
    img = Image.new("RGB", (850, 240), "white")
    ImageDraw.Draw(img).text(
        (40, 50),
        "Rent Agreement - Shop 21",
        font=ImageFont.truetype(str(font), 48),
        fill="black",
    )
    out = io.BytesIO()
    img.save(out, "PNG")
    result = media.isolate(out.getvalue())
    assert result["kind"] == "rent" and any(
        "21" in r["value"] and r["box"] for r in result["values"]
    ), result


@pytest.mark.parametrize(
    "text,lang",
    [
        ("I run a bakery in Meerut. What should I prepare?", "en"),
        ("मैं मेरठ में बेकरी खोलना चाहता हूँ।", "hi"),
        ("अगर नोएडा में second branch खोलूं तो क्या होगा?", "hi"),
    ],
)
def test_local_audio(text, lang):
    raw = media.speak(text, lang)
    assert raw.startswith(b"RIFF") and len(raw) > 10000
    if os.getenv("SAMVAY_SPEECH_TEST") == "yes":
        result = media.transcribe(raw, lang)
        print(ascii(result))
        assert result["text"] and result["language"] == lang
