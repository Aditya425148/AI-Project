import ctypes as C
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import threading
import wave
from datetime import date
from functools import lru_cache
from pathlib import Path

from .store import ROOT, cipher, dump, fail, now, rows, uid


def parse(raw):
    import numpy as np
    import pypdfium2 as pdf
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = 12000000
    if raw.startswith(b"%PDF-"):
        if re.search(
            rb"/(JavaScript|JS|Launch|OpenAction|EmbeddedFile|RichMedia)\b", raw
        ):
            raise ValueError()
        doc = pdf.PdfDocument(raw)
        if not 1 <= len(doc) <= 10:
            raise ValueError()

        def page(i):
            p = doc[i]
            text = p.get_textpage().get_text_range()[:16000]
            if len(text.strip()) >= 10:
                return text, None
            w, h = p.get_size()
            if min(w, h) < 1:
                raise ValueError()
            return "", p.render(scale=min(2, 1800 / max(w, h))).to_pil()

        count = len(doc)
    elif raw.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")):
        count = 1

        def page(i):
            im = Image.open(io.BytesIO(raw), formats=["JPEG", "PNG"])
            if im.width * im.height > 12000000:
                raise ValueError()
            im.thumbnail((1800, 1800))
            return "", im.convert("RGB")
    else:
        raise ValueError()
    values = []
    bad = []
    kind = "other"
    ocr = None
    for i in range(count):
        text, img = page(i)
        lines = [(line, 1, None) for line in text.splitlines()]
        if img:
            from rapidocr_onnxruntime import RapidOCR

            if ocr is None:
                ocr = RapidOCR()
            result, _ = ocr(np.array(img), box_thresh=0.28, text_score=0.25)
            lines = []
            for box, word, score in result or []:
                score = float(score)
                if lines:
                    prev, conf, left = lines[-1]
                    height = max(1, left[2][1] - left[0][1])
                    if (
                        abs(left[0][1] - box[0][1]) < 0.45 * height
                        and 0 <= box[0][0] - left[1][0] + 5 < height * 1.6
                    ):
                        lines[-1] = (
                            prev + " " + word,
                            min(conf, score),
                            [left[0], box[1], box[2], left[3]],
                        )
                        continue
                lines.append((word, score, box))
            for idx, (word, score, box) in enumerate(lines):
                if score < 0.75 and "shop" in word.lower():
                    x, y = map(int, box[0])
                    right, bottom = map(int, box[2])
                    image = np.array(img)[
                        max(0, y - 2) : bottom + 2, max(0, x - 2) : right + 5
                    ]
                    if image.size:
                        retry, _ = ocr.text_recognizer([image])
                        if (
                            retry
                            and retry[0][1] > score
                            and re.sub(r"\s", "", word).lower()
                            == re.sub(r"\s", "", retry[0][0]).lower()
                        ):
                            lines[idx] = (word, float(retry[0][1]), box)
        if not any(len(t.strip()) >= 3 and c >= 0.6 for t, c, _ in lines):
            bad.append(i + 1)
        for t, c, box in lines:
            if re.search(r"\b(rent|lease|tenancy)\s*agreement", t, re.IGNORECASE):
                kind = "rent"
            elif kind == "other" and re.search("electricity bill", t, re.IGNORECASE):
                kind = "utility"
            for field, pattern in {
                "address": r"\b(shop\s*(?:no\.?\s*)?\d+[a-z]?)\b",
                "expiry": r"(?:expiry|expires|valid until)\D*(\d{4}-\d\d-\d\d)",
                "name": r"(?:business name|tenant)\s*[:\-]\s*([\w .]{2,75})",
                "city": r"\b(Meerut|Noida|Delhi)\b",
            }.items():
                for m in re.finditer(pattern, t, re.IGNORECASE):
                    if len(values) < 50:
                        values.append(
                            {
                                "field": field,
                                "value": m[1].strip(),
                                "confidence": round(c, 3),
                                "page": i + 1,
                                "box": box,
                            }
                        )
    return {"kind": kind, "values": values, "unreadable": bad, "pages": count}


def isolate(raw):
    try:
        r = subprocess.run(
            [sys.executable, "-m", "app.media"],
            cwd=ROOT.parent,
            input=raw,
            capture_output=True,
            timeout=55,
            check=True,
            env={
                k: v
                for k, v in os.environ.items()
                if k.upper()
                in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "WINDIR", "USERPROFILE")
            },
        )
        return json.loads(r.stdout.split(b"JSON_RESULT")[-1])
    except subprocess.TimeoutExpired:
        fail("parser_timeout")
    except (ValueError, OSError, subprocess.CalledProcessError):
        fail("unsupported_attachment")


def files(d, b, ids=()):
    result = []
    for r in rows(
        d,
        "select id,name,analysis,scope,expires,revision,address from files where b=?",
        b,
    ):
        if r["expires"] and r["expires"] < date.today().isoformat():
            continue
        if r["scope"] == "task" and r["id"] not in ids:
            continue
        result.append(unpack(r))
    return result


def unpack(r):
    r.update(json.loads(cipher().decrypt(r.pop("analysis"))))
    return r


def upload(d, b, name, raw, scope, analysis, replace=None):
    digest = hashlib.sha256(raw).hexdigest()
    prior = d.execute(
        "select id,scope from files where b=? and digest=?", (b, digest)
    ).fetchone()
    if prior and not replace:
        if prior[1] == "task" and scope == "vault":
            d.execute(
                "update files set scope='vault',name=? where b=? and id=?",
                (name[:100], b, prior[0]),
            )
        return {"id": prior[0], "duplicate": True}
    if prior and prior[0] != replace:
        fail("duplicate")
    id = uid()
    revision = 1
    if replace:
        from .store import one

        revision += one(d, "select revision from files where b=? and id=?", b, replace)[
            "revision"
        ]
        d.execute("delete from files where b=? and id=?", (b, replace))
    d.execute(
        "insert into files values(?,?,?,?,?,?,?,?,?,?,?)",
        (
            id,
            b,
            name[:100],
            digest,
            cipher().encrypt(raw),
            cipher().encrypt(dump(analysis).encode()),
            scope,
            "",
            revision,
            "",
            now(),
        ),
    )
    return dict(id=id, **analysis)


def premises(f):
    if not f.get("address"):
        return ""
    return hashlib.sha256(
        dump(
            [str(f.get(k, "")).casefold().strip() for k in ("address", "city", "state")]
        ).encode()
    ).hexdigest()


def verify(f, docs):
    conflicts = []
    reused = []
    blocked = []
    for r in docs:
        reasons = []
        if r["scope"] != "premises":
            reasons.append("consent")
        if (
            r["unreadable"]
            or not r["values"]
            or any(v["confidence"] < 0.75 for v in r["values"])
        ):
            reasons.append("quality")
        if not f.get("address") or r["address"] != premises(f):
            reasons.append("premises")
        for x in r["values"]:
            k = x["field"]
            v = x["value"]
            if k == "expiry":
                if v < date.today().isoformat():
                    reasons.append("expired")
            elif k in f and f[k].casefold() != v.casefold():
                reasons.append("conflict")
                conflicts.append(
                    {
                        "id": r["id"],
                        "field": k,
                        "old": f[k],
                        "new": v,
                        "page": x["page"],
                    }
                )
        if r["kind"] not in ("rent", "utility") or not any(
            x["field"] == "address" for x in r["values"]
        ):
            reasons.append("type")
        if reasons:
            blocked.append({"id": r["id"], "reasons": list(set(reasons))})
        else:
            reused.append(
                {
                    "id": r["id"],
                    "kind": r["kind"],
                    "name": r["name"],
                    "pages": sorted({v["page"] for v in r["values"]}),
                }
            )
    return {"conflicts": conflicts, "reused": reused, "blocked": blocked}


MODEL = os.getenv("WHISPER_MODEL") or (
    "small" if (ROOT.parent / ".venv/small/model.bin").exists() else "base"
)


def model_path():
    path = ROOT.parent / ".venv" / MODEL
    return str(path) if (path / "model.bin").exists() else MODEL


@lru_cache(maxsize=1)
def whisper():
    try:
        from faster_whisper import WhisperModel

        return WhisperModel(
            model_path(),
            device="cpu",
            compute_type="int8",
            local_files_only=True,
            cpu_threads=4,
        )
    except ImportError:
        fail("missing_dependency", 503)
    except (ValueError, RuntimeError, OSError):
        fail("missing_model", 503)


speech_lock = threading.Lock()


def transcribe(raw, hint=None):
    try:
        import av
        import numpy as np

        parts = []
        with av.open(
            io.BytesIO(raw), options={"protocol_whitelist": "fileless"}
        ) as container:
            if container.format.name.split(",")[0] not in (
                "matroska",
                "wav",
                "mov",
                "ogg",
                "mp3",
                "aac",
            ):
                fail("unsupported_codec")
            resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
            length = 0
            for frame in container.decode(audio=0):
                for p in resampler.resample(frame):
                    length += p.samples
                    if length > 16000 * 95:
                        fail("audio_too_long")
                    parts.append(p.to_ndarray().flatten())
            parts.extend(p.to_ndarray().flatten() for p in resampler.resample(None))
        if not parts:
            fail("silent_audio")
        samples = np.concatenate(parts).astype("float32") / 32768
    except ImportError:
        fail("missing_dependency")
    except Exception as e:
        if hasattr(e, "detail"):
            raise
        fail("unsupported_codec")
    if len(samples) < 3200 or np.sqrt(np.mean(samples**2)) < 0.001:
        fail("silent_audio")
    with speech_lock:
        model = whisper()
        try:
            segments, info = model.transcribe(
                samples,
                language=hint,
                initial_prompt="\u0939\u093f\u0902\u0926\u0940 \u092e\u0947\u0902 \u092c\u093e\u0924\u091a\u0940\u0924\u0964"
                if hint == "hi"
                else None,
                task="transcribe",
                beam_size=3,
                vad_filter=True,
                condition_on_previous_text=False,
            )
            result = [
                s for s in segments if s.no_speech_prob < 0.55 and s.avg_logprob > -1.25
            ]
        except (RuntimeError, OSError, ValueError, IndexError):
            fail("transcription_failed", 503)
    text = " ".join(s.text.strip() for s in result).strip()
    if not text or re.search("[\u0600-\u06ff]", text):
        fail("unclear_audio")
    return {
        "text": text,
        "language": info.language,
        "review": bool(re.search(r"\d", text))
        or any(s.avg_logprob < -0.4 for s in result),
    }


@lru_cache(maxsize=1)
def synth():
    import espeakng_loader as loader

    lib = loader.load_library()
    if lib is None:
        fail("tts_unavailable", 503)
    rate = lib.espeak_Initialize(
        2, 0, str(Path(loader.get_data_path()).parent).encode(), 0
    )
    if rate <= 0:
        fail("tts_unavailable", 503)
    return lib, rate


tts_lock = threading.Lock()


def speak(text, lang):
    if lang == "hi":
        mapping = json.loads((ROOT / "pronunciation.json").read_text(encoding="utf-8"))
        text = re.sub(r"\b[A-Za-z]+\b", lambda m: mapping.get(m[0].lower(), m[0]), text)
    text = re.sub(r"https?://\S+|\S*[*•]{2,}\S*|\b[A-Z0-9]{8,}\b", "", text)
    with tts_lock:
        lib, rate = synth()
        audio = []

        @C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_int, C.c_void_p)
        def receive(buf, n, events):
            if buf and n:
                audio.append(C.string_at(buf, n * 2))
            return 0

        lib.espeak_SetSynthCallback(receive)
        lib.espeak_SetParameter(1, 145, 0)
        voice = (
            b"hi"
            if lang == "hi" and re.search("[ऀ-ॿ]", text)
            else b"en-in"
            if lang == "hi"
            else b"en"
        )
        if lib.espeak_SetVoiceByName(voice):
            lib.espeak_SetVoiceByName(b"en")
        data = text.encode()
        lib.espeak_Synth(data, len(data) + 1, 0, 1, 0, 1, None, None)
        if not audio:
            fail("tts_unavailable", 503)
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setparams((1, 2, rate, 0, "NONE", "NONE"))
            w.writeframes(b"".join(audio))
        return out.getvalue()


if __name__ == "__main__":
    print("JSON_RESULT" + dump(parse(sys.stdin.buffer.read())))
