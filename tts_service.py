"""German Text-to-Speech service using Microsoft edge-tts neural voices.

Provides async helpers that return raw MP3 bytes; callers decide how to deliver
them (StreamingResponse, st.audio, Audio object, etc.).
"""

from __future__ import annotations

import asyncio
import io
from typing import Literal

try:
    import edge_tts
except ImportError:  # pragma: no cover - optional runtime dependency
    edge_tts = None  # type: ignore[assignment]


class TTSServiceError(Exception):
    """Raised when German TTS synthesis cannot be completed."""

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
    if edge_tts is None:
        raise TTSServiceError("edge-tts is not installed. Run: pip install edge-tts")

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
        asyncio.get_running_loop()
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(asyncio.run, synthesize(text, voice, rate))
            return future.result(timeout=30)
    except RuntimeError:
        return asyncio.run(synthesize(text, voice, rate))
