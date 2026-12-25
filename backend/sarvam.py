"""Sarvam TTS/STT adapter for public Flash and explicitly enabled preview Pro."""
import base64
import binascii
from dataclasses import dataclass
import io
import re
import time
import wave

import httpx

from .cases import Case

BASE_URL = "https://api.sarvam.ai"
TTS_MODEL = "bulbul:v4-flash"
PRO_TTS_MODEL = "bulbul:v4-pro"
STT_MODEL = "saaras:v4"
# Same shared persona for Flash/Pro comparisons, as confirmed in model guidance.
SPEAKER = "simran_en_customer"
PRO_TEXT_LIMIT = 500
MAX_WAV_BYTES = 2_000_000


class PipelineError(RuntimeError):
    """Safe errors never include raw upstream bodies or credentials."""


@dataclass(frozen=True)
class PipelineResult:
    audio: bytes
    transcript: str
    latency_ms: float
    model: str
    speaker: str
    request_ids: dict[str, str]
    warnings: tuple[str, ...]


def _request_id(body: dict, api_key: str) -> str | None:
    value = body.get("request_id")
    if isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", value) and (not api_key or api_key not in value):
        return value
    return None


def _warnings(body: dict, api_key: str) -> tuple[str, ...]:
    """Only a bounded, sanitized warning summary; never raw response bodies."""
    raw = body.get("warnings")
    if raw is None:
        raw = body.get("warning")
    items = raw if isinstance(raw, list) else [raw] if raw is not None else []
    result = []
    for item in items[:5]:
        if isinstance(item, dict):
            item = item.get("message") or item.get("code")
        if not isinstance(item, str):
            continue
        text = item.replace(api_key, "[redacted]") if api_key else item
        text = "".join(ch if ch.isprintable() else " " for ch in text)[:256].strip()
        if text:
            result.append(text)
    return tuple(result)


def _successful_json(resp: httpx.Response, stage: str, api_key: str, *, pro: bool = False) -> dict:
    if not resp.is_success:
        request_id = None
        try:
            error_body = resp.json()
            if isinstance(error_body, dict):
                request_id = _request_id(error_body, api_key)
        except ValueError:
            pass
        if pro and resp.status_code == 422:
            message = "Bulbul Pro request rejected (HTTP 422). Check that preview access is enabled and the request meets the preview constraints."
        elif resp.status_code == 403:
            message = f"{stage} rejected credentials or access (HTTP 403). Check your Sarvam key and permissions."
        else:
            message = f"{stage} failed (HTTP {resp.status_code}). Check your Sarvam permissions or quota."
        if request_id:
            message += f" Request ID: {request_id}."
        raise PipelineError(message)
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


def run_pipeline(case: Case, api_key: str, *, tts_model: str = "flash", client: httpx.Client | None = None) -> PipelineResult:
    """Two bounded calls, with no automatic retries or Flash fallback."""
    if tts_model not in {"flash", "pro"}:
        raise PipelineError("Unsupported TTS model selection.")
    pro = tts_model == "pro"
    if case.pro_only and not pro:
        raise PipelineError("This tagged expression test requires Bulbul Pro.")
    if pro and len(case.text) > PRO_TEXT_LIMIT:
        raise PipelineError("Bulbul Pro text must not exceed 500 characters, including tags.")
    model = PRO_TTS_MODEL if pro else TTS_MODEL
    speaker = SPEAKER
    # Preview requests are given a longer timeout; normal requests unchanged.
    timeout = httpx.Timeout(120.0 if pro else 45.0, connect=10.0)
    own_client = client is None
    if client is None:
        client = httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False)
    headers = {"api-subscription-key": api_key}
    started = time.perf_counter()
    try:
        payload = {
            "text": case.text,
            "language_code": case.language_code,
            "model": model,
            "speaker": speaker,
            "speech_sample_rate": 16000,
            "output_audio_codec": "wav",
        }
        response = client.post(f"{BASE_URL}/text-to-speech", headers=headers, json=payload, timeout=timeout)
        tts_body = _successful_json(response, "Bulbul", api_key, pro=pro)
        audio = _audio(tts_body)
        response = client.post(
            f"{BASE_URL}/speech-to-text",
            headers=headers,
            files={"file": ("sample.wav", audio, "audio/wav")},
            data={
                "model": STT_MODEL,
                "language_code": case.language_code,
                "mode": case.stt_mode,
            },
            timeout=httpx.Timeout(45.0, connect=10.0),
        )
        stt_body = _successful_json(response, "Saaras", api_key)
        transcript = stt_body.get("transcript")
        if not isinstance(transcript, str):
            raise PipelineError("Saaras returned no transcript.")
        ids = {}
        for label, body in (("tts", tts_body), ("stt", stt_body)):
            request_id = _request_id(body, api_key)
            if request_id:
                ids[label] = request_id
        return PipelineResult(
            audio, transcript, round((time.perf_counter() - started) * 1000, 1),
            model, speaker, ids, _warnings(tts_body, api_key) + _warnings(stt_body, api_key),
        )
    except httpx.RequestError:
        raise PipelineError("Sarvam connection failed or timed out.") from None
    finally:
        if own_client:
            client.close()
