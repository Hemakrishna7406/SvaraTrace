"""Authenticated opt-in advisory actions for server-stored curated live evidence."""
import os
import sqlite3
from threading import Lock
from typing import Literal

from fastapi import APIRouter, HTTPException, Path, Request, Response

from .artifacts import audio_for_run
from .dictate import DictateError, evaluate_dictate, validate_wav
from .auth import auth_required, require_workspace, verify_origin
from .cases import CASE_BY_ID
from .evaluation import evaluate
from .history import read_live_run
from .sarvam import TTS_MODEL, PRO_TTS_MODEL, STT_MODEL
from .triage import TriageError, analyze_evidence
from .semantic import AdapterError, translate_evidence, evaluate_prism, translation_model

router = APIRouter(prefix="/api/runs")
_lock = Lock()
_attempts = {}
_FLAGS = {"analysis": "SVARATRACE_ANALYSIS_ENABLED", "translation": "SVARATRACE_TRANSLATION_ENABLED",
          "prism": "SVARATRACE_PRISM_ENABLED", "dictate": "SVARATRACE_DICTATE_ENABLED"}
_LIMITS = {"analysis": "SVARATRACE_MAX_ANALYSIS_RUNS", "translation": "SVARATRACE_MAX_TRANSLATION_RUNS",
           "prism": "SVARATRACE_MAX_PRISM_RUNS", "dictate": "SVARATRACE_MAX_DICTATE_RUNS"}


def action_available(action: str) -> bool:
    return (auth_required() and bool(os.getenv("SARVAM_API_KEY", "").strip())
            and os.getenv(_FLAGS[action], "").lower() == "true")


def max_attempts(action: str) -> int:
    try:
        return max(0, min(50, int(os.getenv(_LIMITS[action], "10"))))
    except ValueError:
        return 0


def prepare_evidence(row: dict, run_id: str, api_key: str) -> dict:
    """Whitelist fields and recompute scores. No identifiers/audio/notes go upstream."""
    case = CASE_BY_ID.get(row.get("case_id"))
    transcript = row.get("transcript")
    if (case is None or row.get("mode") != "live" or row.get("run_id") != run_id
            or not row.get("history_saved") or row.get("reference") != case.reference
            or not isinstance(transcript, str) or len(transcript) > 2_000):
        raise HTTPException(422, "Stored evidence is not eligible for advisory analysis.")
    selection = row.get("tts_model")
    expected_model = {"flash": TTS_MODEL, "pro": PRO_TTS_MODEL}.get(selection) if isinstance(selection, str) else None
    if expected_model is None or row.get("model") != expected_model + " → " + STT_MODEL:
        raise HTTPException(422, "Stored model evidence is not eligible for advisory analysis.")
    if api_key and any(api_key in item for item in (case.reference, transcript)):
        raise HTTPException(422, "Stored evidence could not be safely analyzed.")
    wer, checks = evaluate(case.reference, transcript, case.entities)
    return {"reference": case.reference, "transcript": transcript, "language_code": case.language_code,
            "code_mixed": case.code_mixed, "wer": wer, "entity_checks": checks, "model": row["model"]}


@router.post("/{run_id}/advisory/{action}")
def advisory(request: Request, response: Response, action: Literal["analysis", "translation", "prism", "dictate"],
             run_id: str = Path(pattern=r"^[0-9a-f]{32}$")):
    verify_origin(request)
    if not auth_required():
        raise HTTPException(503, "Advisory actions require configured workspace authentication.")
    require_workspace(request)
    response.headers["Cache-Control"] = "no-store"
    if not action_available(action):
        raise HTTPException(503, "This advisory provider is not configured or enabled.")
    try:
        row = read_live_run(run_id)
    except (OSError, sqlite3.Error, ValueError):
        raise HTTPException(503, "Local evidence history is unavailable.") from None
    if row is None:
        raise HTTPException(404, "Saved live evidence was not found.")
    api_key = os.environ["SARVAM_API_KEY"].strip()
    evidence = prepare_evidence(row, run_id, api_key)
    audio = None
    if action == "dictate":
        audio = audio_for_run(run_id)
        if audio is None:
            raise HTTPException(404, "Current-run audio is unavailable or expired; saved history does not retain audio.")
        try:
            validate_wav(audio)
        except DictateError as exc:
            raise HTTPException(422, str(exc)) from None
    # English/unclassified/unsupported translation makes no calls; the
    # same eligibility function selects the provider model and reserves budget.
    needs_provider = action != "translation" or translation_model(evidence) is not None
    if needs_provider:
        with _lock:
            if _attempts.get(action, 0) >= max_attempts(action):
                raise HTTPException(429, "Process-local advisory attempt limit reached.")
            _attempts[action] = _attempts.get(action, 0) + 1
    try:
        if action == "dictate":
            # Only language/mode and exact current audio go to Dictate, not the
            # expected reference or critical entities. Compute both scores locally.
            result = evaluate_dictate(audio, {"language_code": evidence["language_code"],
                                              "code_mixed": evidence["code_mixed"]}, api_key)
            entities = tuple(item["entity"] for item in evidence["entity_checks"])
            raw_wer, raw_checks = evaluate(evidence["reference"], result["transcript"], entities)
            finished_wer, finished_checks = evaluate(evidence["reference"], result["text"], entities)
            result["raw_score"] = {"wer": raw_wer, "entity_checks": raw_checks}
            result["finished_score"] = {"wer": finished_wer, "entity_checks": finished_checks}
        else:
            adapter = {"analysis": analyze_evidence, "translation": translate_evidence, "prism": evaluate_prism}[action]
            result = adapter(evidence, api_key)
    except (TriageError, AdapterError, DictateError) as exc:
        raise HTTPException(502, str(exc)) from None
    # Local run ID only; advisory does not mutate stored evidence or the release gate.
    return {"run_id": run_id, "action": action, "advisory": True, "result": result}
