"""Explicit optional synthetic document and read-only simulated-agent suites."""
from collections import OrderedDict
import os
from threading import Lock
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Path, Request, Response

from .auth import auth_required, require_workspace, verify_origin
from .document_qa import document_case, submit_document, read_document
from .voice_agents_qa import voice_agent_case, voice_agents_available, import_voice_agent_test
from .phase2_common import Phase2Error

router = APIRouter(prefix="/api/suites")
_lock = Lock()
_attempts: dict[str, int] = {}
_document_jobs: OrderedDict[str, str] = OrderedDict()
_LIMITS = {"document_submit": ("SVARATRACE_MAX_DOCUMENT_RUNS", 3, 10),
           "document_status": ("SVARATRACE_MAX_DOCUMENT_POLLS", 20, 100),
           "voice_import": ("SVARATRACE_MAX_VOICE_AGENT_IMPORTS", 10, 30)}


def document_available() -> bool:
    return (auth_required() and bool(os.getenv("SARVAM_API_KEY", "").strip())
            and os.getenv("SVARATRACE_DOCUMENT_ENABLED", "").lower() == "true")


def voice_import_available() -> bool:
    return auth_required() and voice_agents_available()


def _require(request: Request):
    verify_origin(request)
    if not auth_required():
        raise HTTPException(503, "Additional product suites require configured workspace authentication.")
    require_workspace(request)


def _reserve(action: str):
    setting, fallback, ceiling = _LIMITS[action]
    try:
        limit = max(0, min(ceiling, int(os.getenv(setting, str(fallback)))))
    except ValueError:
        limit = 0
    with _lock:
        if _attempts.get(action, 0) >= limit:
            raise HTTPException(429, "Process-local suite attempt limit reached.")
        _attempts[action] = _attempts.get(action, 0) + 1


def _check_document():
    if not document_available():
        raise HTTPException(503, "Document AI suite is not configured or enabled.")


@router.get("")
def suite_catalog(request: Request, response: Response):
    require_workspace(request)
    response.headers["Cache-Control"] = "no-store"
    return {"document": {"available": document_available(), "case": document_case()},
            "voice_agents": {"available": voice_import_available(), "case": voice_agent_case()}}


def _public_document(result: dict, handle: str) -> dict:
    # Provider job identifier never reaches the browser; only the random local
    # handle mapped to an allowed synthetic submission may request its status.
    return {**{k: v for k, v in result.items() if k != "job_id"}, "job_handle": handle}


@router.post("/document/submit")
def document_submit(request: Request, response: Response):
    _require(request)
    _check_document()
    response.headers["Cache-Control"] = "no-store"
    _reserve("document_submit")
    handle = uuid4().hex
    try:
        result = submit_document(os.environ["SARVAM_API_KEY"].strip(), idempotency_key=handle)
    except Phase2Error as exc:
        raise HTTPException(502, str(exc)) from None
    job_id = result.get("job_id")
    if not isinstance(job_id, str) or not job_id:
        raise HTTPException(502, "Document AI returned no valid submission handle.")
    with _lock:
        _document_jobs[handle] = job_id
        while len(_document_jobs) > 10:
            _document_jobs.popitem(last=False)
    return _public_document(result, handle)


@router.post("/document/{job_handle}/status")
def document_status(request: Request, response: Response,
                    job_handle: str = Path(pattern=r"^[0-9a-f]{32}$")):
    _require(request)
    _check_document()
    response.headers["Cache-Control"] = "no-store"
    with _lock:
        job_id = _document_jobs.get(job_handle)
    if job_id is None:
        raise HTTPException(404, "No current synthetic document job with that handle.")
    _reserve("document_status")
    try:
        result = read_document(os.environ["SARVAM_API_KEY"].strip(), job_id, max_polls=1)
    except Phase2Error as exc:
        raise HTTPException(502, str(exc)) from None
    return _public_document(result, job_handle)


@router.post("/voice-agents/import")
def voice_import(request: Request, response: Response):
    _require(request)
    response.headers["Cache-Control"] = "no-store"
    if not voice_import_available():
        raise HTTPException(503, "Synthetic Voice Agents import is not fully configured.")
    _reserve("voice_import")
    try:
        return import_voice_agent_test()
    except Phase2Error as exc:
        raise HTTPException(502, str(exc)) from None
