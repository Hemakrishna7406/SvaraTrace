"""Documented public Sarvam TTS/STT adapter; no credentials leave the server."""
import base64
import binascii
import io
import time
import wave

import httpx

from .cases import Case

BASE_URL = "https://api.sarvam.ai"
TTS_MODEL = "bulbul:v4-flash"
STT_MODEL = "saaras:v4"
# The public docs permit any supported language_code with any persona.
SPEAKER = "simran_en_customer"
MAX_WAV_BYTES = 2_000_000


class PipelineError(RuntimeError):
    """Safe error messages never include upstream response bodies or credentials."""


def _successful_json(resp: httpx.Response, stage: str) -> dict:
    if not resp.is_success:
        raise PipelineError(f"{stage} failed (HTTP {resp.status_code}). Check your Sarvam permissions or quota.")
    try:
        body = resp.json()
    except ValueError:
        raise PipelineError(f"{stage} returned invalid JSON.") from None
    if not isinstance(body, dict):
        raise PipelineError(f"{stage} returned an unexpected response.")
    return body


def _audio(body: dict) -> bytes:
    audios = body.get("audios")
    if not isinstance(audios, list) or not audios or not isinstance(audios[0], str):
        raise PipelineError("Bulbul returned no audio.")
    # Reject oversized input before decoding, and only accept a genuine WAV.
    if len(audios[0]) > ((MAX_WAV_BYTES + 2) // 3) * 4:
        raise PipelineError("Bulbul exceeded the local audio size limit.")
    try:
        audio = base64.b64decode(audios[0], validate=True)
        with wave.open(io.BytesIO(audio), "rb") as wav:
            duration = wav.getnframes() / wav.getframerate()
            if duration <= 0 or duration > 30:
                raise PipelineError("Audio is outside Saaras REST's 30-second duration limit.")
    except (ValueError, wave.Error, EOFError, binascii.Error, ZeroDivisionError):
        raise PipelineError("Bulbul did not return a valid WAV file.") from None
    return audio


def run_pipeline(case: Case, api_key: str, *, client: httpx.Client | None = None) -> tuple[bytes, str, float]:
    """Perform two bounded calls; no retries to avoid unexpected billed usage."""
    own_client = client is None
    if client is None:
        client = httpx.Client(timeout=httpx.Timeout(45.0, connect=10.0), follow_redirects=False, trust_env=False)
    headers = {"api-subscription-key": api_key}
    started = time.perf_counter()
    try:
        response = client.post(
            f"{BASE_URL}/text-to-speech",
            headers=headers,
            json={
                "text": case.text,
                "language_code": case.language_code,
                "model": TTS_MODEL,
                "speaker": SPEAKER,
                "speech_sample_rate": 16000,
                "output_audio_codec": "wav",
            },
        )
        audio = _audio(_successful_json(response, "Bulbul"))
        response = client.post(
            f"{BASE_URL}/speech-to-text",
            headers=headers,
            files={"file": ("sample.wav", audio, "audio/wav")},
            data={
                "model": STT_MODEL,
                "language_code": case.language_code,
                "mode": case.stt_mode,
            },
        )
        transcript = _successful_json(response, "Saaras").get("transcript")
        if not isinstance(transcript, str):
            raise PipelineError("Saaras returned no transcript.")
        return audio, transcript, round((time.perf_counter() - started) * 1000, 1)
    except httpx.RequestError:
        raise PipelineError("Sarvam connection failed or timed out.") from None
    finally:
        if own_client:
            client.close()
