"""FastAPI app for a local or authenticated SvaraTrace test workbench."""
from datetime import datetime, timezone
import os
import sqlite3
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .advisory import action_available, router as advisory_router
from .artifacts import audio_cache as _audio_cache, audio_by_id, remember_audio
from .auth import auth_required, require_workspace, router as auth_router, verify_origin
from .cases import CASES, CASE_BY_ID
from .evaluation import evaluate
from .history import read_runs, record_run
from .suites import router as suites_router, document_available, voice_import_available
from .sarvam import PipelineError, PRO_TEXT_LIMIT, STT_MODEL, run_pipeline

app = FastAPI(title="SvaraTrace", version="0.1.0")
app.include_router(auth_router)
app.include_router(advisory_router)
app.include_router(suites_router)


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: str = Field(min_length=1, max_length=64)
    mode: Literal["fixture", "live"] = "fixture"
    tts_model: Literal["flash", "pro"] = "flash"


def live_available() -> bool:
    return auth_required() and os.getenv("SVARATRACE_LIVE_ENABLED", "").lower() == "true" and bool(os.getenv("SARVAM_API_KEY", "").strip())


def pro_available() -> bool:
    """Configuration flag only; actual provider access is verified per live call."""
    return live_available() and os.getenv("SVARATRACE_PRO_ENABLED", "").lower() == "true"


def max_live_runs() -> int:
    """Conservative process-local cap. Each run attempts at most 2 billed requests."""
    try:
        return max(0, min(100, int(os.getenv("SVARATRACE_MAX_LIVE_RUNS", "20"))))
    except ValueError:
        return 0  # fail closed on malformed configuration


_lock = Lock()
_live_runs = 0


@app.get("/api/health")
def health():
    return {"live_available": live_available(), "pro_available": pro_available(),
            "analysis_available": action_available("analysis"),
            "translation_available": action_available("translation"), "prism_available": action_available("prism"),
            "dictate_available": action_available("dictate"),
            "document_available": document_available(), "voice_agents_available": voice_import_available()}


@app.get("/api/cases")
def list_cases():
    return {"cases": [
        {"id": case.id, "language": case.language, "text": case.text, "entities": list(case.entities),
         "reference": case.reference, "pro_only": case.pro_only, "expected_affect": case.expected_affect,
         "language_code": case.language_code, "base_language": case.base_language,
         "code_mixed": case.code_mixed, "pro_support_status": "candidate_unverified"}
        for case in CASES
    ]}


@app.post("/api/runs")
def run(request: RunRequest, http_request: Request):
    verify_origin(http_request)
    require_workspace(http_request)
    case = CASE_BY_ID.get(request.case_id)
    if case is None:
        raise HTTPException(404, "Unknown curated test case.")
    run_id = uuid4().hex
    audio_url = None
    latency = None
    selected_model = None
    speaker = None
    request_ids = {}
    warnings = []
    if request.mode == "fixture":
        transcript = case.fixture_transcript
        model = "synthetic fixture (no API)"
        notes = "Synthetic transcript for testing the evaluator only. No model, audio, cost, or model latency measured."
    else:
        if not live_available():
            raise HTTPException(503, "Live mode unavailable. Configure workspace authentication and a server-side API key, then explicitly enable live testing.")
        if case.pro_only and request.tts_model != "pro":
            raise HTTPException(422, "Tagged expression tests require Bulbul Pro.")
        if request.tts_model == "pro":
            if not pro_available():
                raise HTTPException(503, "Pro preview not enabled. Confirm your access and set SVARATRACE_PRO_ENABLED=true on the server.")
            if len(case.text) > PRO_TEXT_LIMIT:
                raise HTTPException(422, "Pro text exceeds 500 characters, including tags.")
        global _live_runs
        with _lock:
            if _live_runs >= max_live_runs():
                raise HTTPException(429, "Process-local live run limit reached.")
            _live_runs += 1  # Reserve first; failed calls may still consume credits.
        try:
            result = run_pipeline(case, os.environ["SARVAM_API_KEY"].strip(), tts_model=request.tts_model)
        except PipelineError as exc:
            raise HTTPException(502, str(exc)) from None
        audio, transcript, latency = result.audio, result.transcript, result.latency_ms
        selected_model = request.tts_model
        speaker = result.speaker
        request_ids = result.request_ids
        warnings = list(result.warnings)
        audio_id = remember_audio(run_id, audio)
        audio_url = "/api/audio/" + audio_id
        model = result.model + " → " + STT_MODEL
        notes = f"Round-trip metric; voice={speaker}, STT mode={case.stt_mode}. Transcript mismatches may be caused by TTS, ASR, or formatting; validate by listening. Not a naturalness score."
    if request.tts_model == "pro" and request.mode == "live":
        notes += " This run is per-case preview evidence only; other language and voice combinations are not validated by it."
    if case.pro_only:
        notes += " Markup is excluded from the lexical reference. " + (case.expected_affect or "Listen to judge the intended expression.") + " Affect is not measured."
    wer, checks = evaluate(case.reference, transcript, case.entities)
    data = {
        "run_id": run_id, "created_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "case_id": case.id, "mode": request.mode, "model": model,
        "reference": case.reference, "transcript": transcript, "wer": wer,
        "language_code": case.language_code, "base_language": case.base_language, "code_mixed": case.code_mixed,
        "entity_checks": checks, "latency_ms": latency, "audio_url": audio_url,
        "notes": notes, "tts_model": selected_model, "speaker": speaker,
        "request_ids": request_ids, "warnings": warnings, "expected_affect": case.expected_affect,
        "history_saved": True,
    }
    try:
        record_run(data)
    except (OSError, sqlite3.Error, ValueError):
        data["history_saved"] = False
        data["warnings"].append("Local evidence could not be saved. This evaluation result is still valid.")
    return data


@app.get("/api/history")
def history(request: Request, response: Response):
    require_workspace(request)
    response.headers["Cache-Control"] = "no-store"
    try:
        return {"runs": read_runs(include_live=auth_required())}
    except (OSError, sqlite3.Error, ValueError):
        raise HTTPException(503, "Local evidence history is unavailable.") from None


@app.get("/api/audio/{audio_id}")
def get_audio(audio_id: str, request: Request):
    if not auth_required():
        raise HTTPException(404, "Audio unavailable or expired.")
    require_workspace(request)
    audio = audio_by_id(audio_id)
    if audio is None:
        raise HTTPException(404, "Audio unavailable or expired.")
    return Response(audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})


class RevalidatingFrontend(StaticFiles):
    """Prevent mixing obsolete frontend scripts/styles after a branch update."""
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if path in ("", ".", "index.html") or path.endswith(".html"):
            response.headers["Cache-Control"] = "no-store"
        else:
            response.headers["Cache-Control"] = "no-cache, must-revalidate"
        return response


# API routes must precede the optional static mount.
frontend = Path(__file__).resolve().parents[1] / "frontend"
if frontend.is_dir():
    app.mount("/", RevalidatingFrontend(directory=frontend, html=True), name="frontend")
