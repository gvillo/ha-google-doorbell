"""SDP offer parsing for talkback."""

from pathlib import Path
import importlib.util

PATH = Path(__file__).resolve().parents[1] / "custom_components" / "google_doorbell" / "sdp.py"
SPEC = importlib.util.spec_from_file_location("google_doorbell_sdp", PATH)
assert SPEC and SPEC.loader
sdp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sdp)


def test_recvonly_offer_does_not_send_audio() -> None:
    offer = "\n".join(
        [
            "v=0",
            "m=audio 9 UDP/TLS/RTP/SAVPF 111",
            "a=recvonly",
            "m=video 9 UDP/TLS/RTP/SAVPF 96",
            "a=recvonly",
        ]
    )
    assert sdp.offer_sends_audio(offer) is False


def test_sendrecv_offer_sends_audio() -> None:
    offer = "\n".join(
        [
            "v=0",
            "m=audio 9 UDP/TLS/RTP/SAVPF 111",
            "a=sendrecv",
            "m=video 9 UDP/TLS/RTP/SAVPF 96",
            "a=recvonly",
        ]
    )
    assert sdp.offer_sends_audio(offer) is True
