"""German Text-to-Speech service using Microsoft edge-tts neural voices.

Provides async helpers that return raw MP3 bytes; callers decide how to deliver
them (StreamingResponse, st.audio, Audio object, etc.).
"""

from __future__ import annotations

import asyncio
import io
from typing import Literal

import edge_tts

VOICES: dict[str, str] = {
    "female": "de-DE-KatjaNeural",
    "male": "de-DE-ConradNeural",
}

DEFAULT_VOICE_GENDER: Literal["female", "male"] = "female"


async def synthesize(
    text: str,
    voice: str = VOICES["female"],
    rate: str = "+0%",
) -> bytes:
    """Return MP3 audio bytes for *text* using Microsoft neural TTS.

    Args:
        text:  German text to synthesise.
        voice: Full edge-tts voice name, e.g. ``de-DE-KatjaNeural``.
        rate:  Speech rate modifier, e.g. ``"+0%"``, ``"-20%"``.

    Returns:
        Raw MP3 bytes ready to stream as ``audio/mpeg``.
    """
    if not text or not text.strip():
        return b""

    buf = io.BytesIO()
    communicate = edge_tts.Communicate(text.strip(), voice, rate=rate)
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            buf.write(chunk["data"])
    return buf.getvalue()


async def synthesize_slow(text: str, voice: str = VOICES["female"]) -> bytes:
    """Same as :func:`synthesize` but at a slower pace (–20 %) for learners."""
    return await synthesize(text, voice=voice, rate="-20%")


def synthesize_sync(
    text: str,
    voice: str = VOICES["female"],
    rate: str = "+0%",
) -> bytes:
    """Synchronous wrapper for use in non-async contexts (e.g. Streamlit)."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # Inside an already-running event loop (e.g. Jupyter / Streamlit
            # running under its own loop): run in a thread executor instead.
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(asyncio.run, synthesize(text, voice, rate))
                return future.result(timeout=30)
        return loop.run_until_complete(synthesize(text, voice, rate))
    except RuntimeError:
        return asyncio.run(synthesize(text, voice, rate))
