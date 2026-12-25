"""FastAPI app for a local or authenticated SvaraTrace test workbench."""
from collections import OrderedDict
import os
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .auth import auth_required, require_workspace, router as auth_router, verify_origin
from .cases import CASES, CASE_BY_ID
from .evaluation import evaluate
from .sarvam import PipelineError, SPEAKER, STT_MODEL, TTS_MODEL, run_pipeline

app = FastAPI(title="SvaraTrace", version="0.1.0")
app.include_router(auth_router)


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: str = Field(min_length=1, max_length=64)
    mode: Literal["fixture", "live"] = "fixture"


def live_available() -> bool:
    return auth_required() and os.getenv("SVARATRACE_LIVE_ENABLED", "").lower() == "true" and bool(os.getenv("SARVAM_API_KEY", "").strip())


def max_live_runs() -> int:
    """Conservative process-local cap. Each run attempts at most 2 billed requests."""
    try:
        return max(0, min(100, int(os.getenv("SVARATRACE_MAX_LIVE_RUNS", "20"))))
    except ValueError:
        return 0  # fail closed on malformed configuration


_audio_cache: OrderedDict[str, bytes] = OrderedDict()
_lock = Lock()
_live_runs = 0


@app.get("/api/health")
def health():
    return {"live_available": live_available()}


@app.get("/api/cases")
def list_cases():
    return {"cases": [
        {"id": case.id, "language": case.language, "text": case.text, "entities": list(case.entities)}
        for case in CASES
    ]}


@app.post("/api/runs")
def run(request: RunRequest, http_request: Request):
    verify_origin(http_request)
    require_workspace(http_request)
    case = CASE_BY_ID.get(request.case_id)
    if case is None:
        raise HTTPException(404, "Unknown curated test case.")
    audio_url = None
    latency = None
    if request.mode == "fixture":
        transcript = case.fixture_transcript
        model = "synthetic fixture (no API)"
        notes = "Synthetic transcript for testing the evaluator only. No model, audio, cost, or model latency measured."
    else:
        if not live_available():
            raise HTTPException(503, "Live mode unavailable. Configure workspace authentication and a server-side API key, then explicitly enable live testing.")
        global _live_runs
        with _lock:
            if _live_runs >= max_live_runs():
                raise HTTPException(429, "Process-local live run limit reached.")
            _live_runs += 1  # Reserve first; failed calls may still consume credits.
        try:
            audio, transcript, latency = run_pipeline(case, os.environ["SARVAM_API_KEY"].strip())
        except PipelineError as exc:
            raise HTTPException(502, str(exc)) from None
        audio_id = uuid4().hex
        with _lock:
            _audio_cache[audio_id] = audio
            while len(_audio_cache) > 16:
                _audio_cache.popitem(last=False)
        audio_url = "/api/audio/" + audio_id
        model = TTS_MODEL + " → " + STT_MODEL
        notes = f"Round-trip metric; voice={SPEAKER}, STT mode={case.stt_mode}. Transcript mismatches may be caused by TTS, ASR, or formatting; validate by listening. Not a naturalness score."
    wer, checks = evaluate(case.text, transcript, case.entities)
    return {
        "case_id": case.id, "mode": request.mode, "model": model,
        "reference": case.text, "transcript": transcript, "wer": wer,
        "entity_checks": checks, "latency_ms": latency, "audio_url": audio_url,
        "notes": notes,
    }


@app.get("/api/audio/{audio_id}")
def get_audio(audio_id: str, request: Request):
    require_workspace(request)
    with _lock:
        audio = _audio_cache.get(audio_id)
    if audio is None:
        raise HTTPException(404, "Audio unavailable or expired.")
    return Response(audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})


# API routes must precede the optional static mount.
frontend = Path(__file__).resolve().parents[1] / "frontend"
if frontend.is_dir():
    app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
