"""Secure WebSocket proxy for OpenAI Realtime transcription."""

from __future__ import annotations

import asyncio
import json
import os
from contextlib import suppress
from typing import Any

import websockets
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

OPENAI_REALTIME_URL = "wss://api.openai.com/v1/realtime?intent=transcription"
SAMPLE_RATE = 24_000

app = FastAPI(title="SAMVAY AI transcription service")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv("SAMVAY_ALLOWED_ORIGINS", "http://localhost:3000").split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "openai_configured": bool(os.getenv("OPENAI_API_KEY")),
        "model": "gpt-live-transcribe",
    }


def build_session_update(locale: str) -> dict[str, Any]:
    languages = ["hi", "en"] if locale == "hi" else ["en", "hi"]
    return {
        "type": "session.update",
        "session": {
            "type": "transcription",
            "audio": {
                "input": {
                    "format": {"type": "audio/pcm", "rate": SAMPLE_RATE},
                    "transcription": {
                        "model": "gpt-live-transcribe",
                        "languages": languages,
                        "delay": "low",
                        "prompt": (
                            "Transcribe exactly what the speaker says. Preserve Hindi, English, "
                            "and natural Hinglish code-switching; do not translate Hindi into "
                            "English. This is an Indian business and government support "
                            "conversation involving GST, MSME, Udyam, EPF, ESIC, FSSAI, "
                            "licenses, registrations, compliance, challans, and official "
                            "department names. Keep numbers and technical terms verbatim."
                        ),
                        "keywords": [
                            "SAMVAY AI", "GST", "MSME", "Udyam", "FSSAI", "EPF", "ESIC",
                            "E-way bill", "compliance", "registration",
                        ],
                    },
                    "turn_detection": None,
                }
            },
        },
    }


async def send_json(websocket: WebSocket, payload: dict[str, Any]) -> None:
    with suppress(WebSocketDisconnect, RuntimeError):
        await websocket.send_json(payload)


@app.websocket("/ws/transcription")
async def transcription_socket(browser: WebSocket) -> None:
    await browser.accept()

    upstream = None
    stop_requested = asyncio.Event()
    audio_received = False
    try:
        first_message = json.loads(await browser.receive_text())
        if first_message.get("type") != "start":
            await send_json(browser, {"type": "error", "message": "Expected a start message."})
            await browser.close(code=1003)
            return

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            await browser.send_json({
                "type": "error",
                "code": "missing_server_key",
                "message": "The transcription backend is missing OPENAI_API_KEY.",
            })
            await browser.close(code=1011, reason="server key missing")
            return

        locale = first_message.get("locale", "en")
        if locale not in {"en", "hi"}:
            locale = "en"

        upstream = await websockets.connect(
            OPENAI_REALTIME_URL,
            additional_headers={
                "Authorization": f"Bearer {api_key}",
                "OpenAI-Beta": "realtime=v1",
            },
            max_size=8 * 1024 * 1024,
            ping_interval=20,
            ping_timeout=20,
        )
        await upstream.send(json.dumps(build_session_update(locale)))

        async def browser_to_openai() -> None:
            nonlocal audio_received
            while True:
                message = json.loads(await browser.receive_text())
                message_type = message.get("type")

                if message_type == "audio":
                    audio = message.get("audio")
                    if not isinstance(audio, str) or not audio:
                        continue
                    await upstream.send(json.dumps({
                        "type": "input_audio_buffer.append",
                        "audio": audio,
                    }))
                    audio_received = True
                    sequence = message.get("seq")
                    if isinstance(sequence, int):
                        await send_json(browser, {"type": "ack", "seq": sequence})
                elif message_type == "stop":
                    if audio_received:
                        await upstream.send(json.dumps({"type": "input_audio_buffer.commit"}))
                    else:
                        await send_json(browser, {"type": "completed", "transcript": "", "empty": True})
                        stop_requested.set()
                    await stop_requested.wait()
                    return

        async def openai_to_browser() -> None:
            async for raw_message in upstream:
                event = json.loads(raw_message)
                event_type = event.get("type")

                if event_type == "session.updated":
                    await send_json(browser, {"type": "ready"})
                elif event_type == "conversation.item.input_audio_transcription.delta":
                    await send_json(browser, {
                        "type": "partial",
                        "item_id": event.get("item_id", "unknown"),
                        "text": event.get("delta", ""),
                    })
                elif event_type == "conversation.item.input_audio_transcription.completed":
                    await send_json(browser, {
                        "type": "final",
                        "item_id": event.get("item_id", "unknown"),
                        "text": event.get("transcript", ""),
                    })
                    await send_json(browser, {"type": "completed"})
                    stop_requested.set()
                elif event_type == "conversation.item.input_audio_transcription.failed":
                    error = event.get("error") or {}
                    await send_json(browser, {
                        "type": "error",
                        "message": error.get("message", "OpenAI could not transcribe this audio."),
                    })
                    stop_requested.set()
                elif event_type == "error":
                    error = event.get("error") or {}
                    await send_json(browser, {
                        "type": "error",
                        "code": error.get("code"),
                        "message": error.get("message", "OpenAI transcription failed."),
                    })
                    stop_requested.set()

        browser_task = asyncio.create_task(browser_to_openai())
        upstream_task = asyncio.create_task(openai_to_browser())
        done, pending = await asyncio.wait(
            {browser_task, upstream_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in done:
            with suppress(WebSocketDisconnect, websockets.exceptions.ConnectionClosed, Exception):
                task.result()
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
    except WebSocketDisconnect:
        pass
    except websockets.exceptions.ConnectionClosed as error:
        await send_json(browser, {
            "type": "error",
            "message": f"Transcription connection closed: {error.reason or 'unknown reason'}",
        })
    except Exception as error:
        await send_json(browser, {"type": "error", "message": str(error)})
    finally:
        if upstream is not None:
            with suppress(Exception):
                await upstream.close()
        with suppress(Exception):
            await browser.close()
