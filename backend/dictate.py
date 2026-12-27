"""Same-audio Dictate review for trusted, current-session PCM WAV evidence.

Provider reference: https://docs.sarvam.ai/api-reference/dictate/clip
No arbitrary uploads, URLs, filesystem paths, reference text, vocabulary or
context. A caller must enforce authentication, cache provenance and spending.
"""
from contextlib import nullcontext
import io
import json
import math
import wave

import httpx

DICTATE_URL = "https://api.sarvam.ai/v2/dictate"
DICTATE_MODEL = "dictate-v1-2026-11-04"
MAX_WAV_BYTES = 10_000_000
MAX_RESPONSE_BYTES = 256 * 1024
MAX_TEXT_CHARS = 16_000
TIMEOUT = httpx.Timeout(60.0, connect=10.0, write=30.0)
# Only the eleven evaluated base languages in the SvaraTrace corpus.
LANGUAGES = frozenset({"bn-IN", "en-IN", "gu-IN", "hi-IN", "kn-IN", "ml-IN",
                       "mr-IN", "or-IN", "pa-IN", "ta-IN", "te-IN"})
DEGRADED = frozenset({"llm_timeout", "llm_error", "llm_guard_failed",
                      "llm_context_limit", "asr_error", "asr_timeout"})


class DictateError(RuntimeError):
    """Fixed safe errors never include raw upstream responses or credentials."""


def validate_wav(audio: bytes) -> float:
    """Reject invalid, truncated, empty, oversized or >=30-second local WAV."""
    if not isinstance(audio, bytes) or not 0 < len(audio) <= MAX_WAV_BYTES:
        raise DictateError("Dictate requires a cached WAV up to 10 MB.")
    try:
        with wave.open(io.BytesIO(audio), "rb") as wav:
            frames, rate = wav.getnframes(), wav.getframerate()
            frame_size = wav.getnchannels() * wav.getsampwidth()
            if not 0 < rate or not 0 < frames or not 0 < frame_size:
                raise DictateError("Dictate requires nonempty PCM audio.")
            duration = frames / rate
            if not 0 < duration < 30:
                raise DictateError("Dictate requires audio shorter than 30 seconds.")
            if frames * frame_size > len(audio) or len(wav.readframes(frames)) != frames * frame_size:
                raise DictateError("Dictate requires a complete WAV file.")
    except (wave.Error, EOFError, ValueError, OverflowError, ZeroDivisionError):
        raise DictateError("Dictate requires a valid PCM WAV file.") from None
    return duration


def _text(value, api_key: str, max_chars: int = MAX_TEXT_CHARS) -> str:
    if (not isinstance(value, str) or len(value) > max_chars or api_key in value
            or any(ord(ch) < 32 and ch not in "\n\r\t" for ch in value)
            or any(0xD800 <= ord(ch) <= 0xDFFF for ch in value)):
        raise DictateError("Dictate returned invalid text.")
    return value


def _usage(value, duration: float) -> dict:
    if not isinstance(value, dict):
        raise DictateError("Dictate returned invalid usage.")
    secs = value.get("audio_duration_s")
    if (type(secs) not in (int, float) or not 0 < secs <= 30
            or not math.isfinite(secs) or abs(secs - duration) > 0.1):
        raise DictateError("Dictate returned invalid audio duration.")
    result = {"audio_duration_s": float(secs)}
    for field in ("words", "llm_input_tokens", "llm_output_tokens"):
        # Provider metadata can omit counts even when the text is valid.
        # Keep unknown counts null; never infer them from the transcript.
        count = value.get(field)
        if count is None:
            result[field] = None
        elif type(count) is int and 0 <= count <= 1_000_000:
            result[field] = count
        else:
            raise DictateError("Dictate returned invalid usage counts.")
    return result


def _corrections(value, api_key: str) -> list:
    if not isinstance(value, list) or len(value) > 1000:
        raise DictateError("Dictate returned invalid corrections.")
    result = []
    for entry in value:
        if (not isinstance(entry, dict) or entry.get("source") not in ("vocabulary", "reference")):
            raise DictateError("Dictate returned an invalid correction.")
        result.append({"heard": _text(entry.get("heard"), api_key, 500),
                       "wrote": _text(entry.get("wrote"), api_key, 500),
                       "source": entry["source"]})
    return result


def _parse(body: dict, api_key: str, duration: float, language: str, mode: str) -> dict:
    if not isinstance(body, dict) or body.get("model") != DICTATE_MODEL:
        raise DictateError("Dictate returned an unexpected model or response.")
    transcript = _text(body.get("transcript"), api_key)
    text = _text(body.get("text"), api_key)
    degraded = body.get("degraded")
    if "degraded" not in body or (degraded is not None and
            (not isinstance(degraded, str) or degraded not in DEGRADED)):
        raise DictateError("Dictate returned an unknown finishing state.")
    if degraded is not None and text != transcript:
        raise DictateError("Dictate returned inconsistent degraded text.")
    detected = body.get("language_code")
    if "language_code" not in body or (detected is not None and
            (not isinstance(detected, str) or detected not in LANGUAGES)):
        raise DictateError("Dictate returned an invalid language code.")
    usage = _usage(body.get("usage"), duration)
    corrections = _corrections(body.get("corrections"), api_key)
    notes = ("Dictate finishing did not complete; finished text is raw fallback, not a successful cleanup."
             if degraded else
             "Dictate raw recognition and finished text from the same cached audio. Cleanup may alter wording or meaning.")
    missing_usage_fields = [f for f in ("words", "llm_input_tokens", "llm_output_tokens") if usage[f] is None]
    if missing_usage_fields:
        notes += " Some provider usage counts are unavailable; no cost or token estimate was inferred."
    if not transcript.strip() and not text.strip():
        notes += " No speech text was returned."
    return {
        "model": DICTATE_MODEL, "status": "degraded" if degraded else "completed",
        "language_code": detected, "requested_language_code": language, "mode": mode,
        "transcript": transcript, "text": text, "degraded": degraded,
        "corrections": corrections, "usage": usage, "missing_usage_fields": missing_usage_fields, "notes": notes,
    }


def evaluate_dictate(audio: bytes, evidence: dict, api_key: str,
                     *, client: httpx.Client | None = None) -> dict:
    """One explicitly authorized provider attempt using server-held WAV bytes.

    Compare Dictate raw and finished output independently. Do not count either
    as measured pronunciation quality or treat cleanup as proof of correctness.
    """
    duration = validate_wav(audio)
    if not isinstance(evidence, dict):
        raise DictateError("Dictate requires curated language metadata.")
    language = evidence.get("language_code")
    language = "or-IN" if language == "od-IN" else language
    mixed = evidence.get("code_mixed")
    if not isinstance(language, str) or language not in LANGUAGES or type(mixed) is not bool:
        raise DictateError("Dictate requires a supported curated language and code-mix mode.")
    if not isinstance(api_key, str) or not api_key.strip() or any(ch.isspace() for ch in api_key):
        raise DictateError("A server-side Sarvam credential is required.")
    mode = "codemix" if mixed else "transcribe"
    # No reference or vocabulary: the same-audio comparison must not leak answers.
    form = {"language_code": language, "mode": mode, "model": DICTATE_MODEL,
            "style": json.dumps({"preset": "clean"}, separators=(",", ":"))}
    manager = nullcontext(client) if client is not None else httpx.Client(
        timeout=TIMEOUT, follow_redirects=False, trust_env=False)
    try:
        with manager as active:
            with active.stream("POST", DICTATE_URL, headers={"api-subscription-key": api_key},
                               data=form, files={"file": ("sample.wav", audio, "audio/wav")},
                               timeout=TIMEOUT, follow_redirects=False) as response:
                if not response.is_success:
                    raise DictateError(f"Dictate failed (HTTP {response.status_code}). Check access, quota or configuration.")
                content = bytearray()
                for chunk in response.iter_bytes():
                    if len(content) + len(chunk) > MAX_RESPONSE_BYTES:
                        raise DictateError("Dictate exceeded the local response size limit.")
                    content.extend(chunk)
        body = json.loads(content)
    except (httpx.RequestError, ValueError, UnicodeError):
        raise DictateError("Dictate returned an invalid response or the connection failed.") from None
    return _parse(body, api_key, duration, language, mode)
