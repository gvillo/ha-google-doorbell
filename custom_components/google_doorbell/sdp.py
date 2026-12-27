"""SDP helpers for Google Home WebRTC offers."""

from __future__ import annotations


def offer_sends_audio(offer_sdp: str) -> bool:
    """Return whether the browser offer can send microphone audio."""
    audio = False
    for line in offer_sdp.splitlines():
        if line.startswith("m=audio"):
            audio = True
            continue
        if line.startswith("m="):
            audio = False
            continue
        if audio and line.strip() in {"a=sendrecv", "a=sendonly"}:
            return True
    return False
