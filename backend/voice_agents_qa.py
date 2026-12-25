"""Read-only evidence import for one explicitly configured synthetic Voice Agents test.

This adapter does not create agents/suites, start simulations, call phones, invoke
tools, or write to the provider. It accepts no request-supplied provider IDs.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import os

import httpx

from .phase2_common import Phase2Error, client_context, request_json, require_id

CASE_ID = "voice-agent-import-01"
MODEL = "Sarvam Voice Agents"
_BASE = "https://apps.sarvam.ai/api/evals/v1"
_PREFIX = "SVARATRACE_VOICE_AGENT_"


@dataclass(frozen=True)
class _Config:
    api_key: str = field(repr=False)
    org: str
    workspace: str
    suite: str
    run: str
    case: str
    app: str
    version: int

    @property
    def run_endpoint(self) -> str:
        return f"{_BASE}/{self.org}/{self.workspace}/test-suites/{self.suite}/runs/{self.run}"


def _config() -> _Config:
    if os.getenv(_PREFIX + "IMPORT_ENABLED", "").lower() != "true":
        raise Phase2Error("Voice Agents import is disabled on this server.")
    if os.getenv(_PREFIX + "SYNTHETIC_ONLY", "").lower() != "true":
        raise Phase2Error("Operator must confirm the configured run contains only synthetic test conversations.")
    api_key = os.getenv("SARVAM_VOICE_AGENTS_API_KEY", "").strip()
    if not api_key or "\r" in api_key or "\n" in api_key:
        raise Phase2Error("Voice Agents workspace API key is not configured.")
    names = ("ORG_ID", "WORKSPACE_ID", "SUITE_ID", "RUN_ID", "CASE_ID", "APP_ID")
    ids = [require_id(os.getenv(_PREFIX + name, "").strip(), "Voice Agents " + name.lower())
           for name in names]
    version = os.getenv(_PREFIX + "APP_VERSION", "").strip()
    if not version.isascii() or not version.isdigit() or len(version) > 9 or int(version) < 1:
        raise Phase2Error("Voice Agents committed app version must be a positive integer.")
    return _Config(api_key, *ids, int(version))


def voice_agents_available() -> bool:
    """Configuration health only. No provider access or entitlement is inferred."""
    try:
        _config()
    except Phase2Error:
        return False
    return True


def voice_agent_case() -> dict:
    return {
        "id": CASE_ID, "language": "Configured synthetic scenario",
        "title": "Voice Agents simulated test evidence",
        "input": "Read one existing operator-approved synthetic test case run at its committed app version.",
        "model": MODEL, "estimated_cost_inr": 0,
        "note": "Read-only import; no test run, real call, deployment, or external action is started. "
                "The operator confirms the configured test has no real user data.",
    }


def _bounded_int(value: object, maximum: int = 20) -> int:
    if type(value) is not int or not 0 <= value <= maximum:
        raise Phase2Error("Voice Agents returned invalid execution counts.")
    return value


def _progress(body: dict, config: _Config) -> dict:
    if (body.get("run_id") != config.run or body.get("test_suite_id") != config.suite
            or body.get("app_id") != config.app or type(body.get("app_version")) is not int
            or body["app_version"] != config.version or body.get("scope") != "test_case"):
        raise Phase2Error("Voice Agents returned a different app version, suite, run, or scope.")
    status = body.get("status")
    if status not in ("created", "running", "completed", "failed"):
        raise Phase2Error("Voice Agents returned an unknown run status.")
    count = _bounded_int(body.get("total_executions"))
    frequency = _bounded_int(body.get("frequency"))
    completed = _bounded_int(body.get("completed_executions"))
    passed = _bounded_int(body.get("total_pass"))
    if not 1 <= count == frequency or not passed <= completed <= count or (status == "completed" and completed != count):
        raise Phase2Error("Voice Agents returned inconsistent execution counts.")
    summaries = body.get("test_cases", [])
    if not isinstance(summaries, list) or len(summaries) > 1:
        raise Phase2Error("Voice Agents import is limited to one configured test case.")
    if summaries:
        case = summaries[0]
        if (not isinstance(case, dict) or case.get("test_case_id") != config.case
                or not completed <= _bounded_int(case.get("total_executions")) <= count
                or _bounded_int(case.get("passed")) != passed):
            raise Phase2Error("Voice Agents run does not match the configured test case.")
    elif status == "completed":
        raise Phase2Error("Completed Voice Agents run is missing its test-case summary.")
    return {"case_id": CASE_ID, "model": MODEL, "status": status, "app_version": config.version,
            "scope": "test_case", "total_executions": count, "completed_executions": completed,
            "total_pass": passed}


def _safe_text(value: object, config: _Config, max_length: int, *, allow_empty: bool = False) -> str:
    if (not isinstance(value, str) or len(value) > max_length or (not allow_empty and not value.strip())
            or "\x00" in value):
        raise Phase2Error("Voice Agents returned malformed transcript or verdict text.")
    # Accidental emission of this workspace key in provider evidence must fail
    # closed. The output contains no raw response metadata, IDs or headers.
    if config.api_key in value:
        raise Phase2Error("Voice Agents evidence contained an unexpected credential.")
    return value


def _result(body: dict, config: _Config, progress: dict) -> dict:
    if body.get("run_id") != config.run or body.get("test_case_id") != config.case:
        raise Phase2Error("Voice Agents returned results for a different test.")
    raw = body.get("executions")
    count = progress["total_executions"]
    if not isinstance(raw, list) or len(raw) != count:
        raise Phase2Error("Voice Agents returned incomplete execution evidence.")
    executions, seen = [], set()
    for item in raw:
        if (not isinstance(item, dict) or item.get("run_id") != config.run
                or item.get("test_suite_id") != config.suite or item.get("test_case_id") != config.case):
            raise Phase2Error("Voice Agents returned a mismatched execution.")
        index = item.get("frequency_index")
        if type(index) is not int or not 0 <= index < count or index in seen:
            raise Phase2Error("Voice Agents returned invalid execution indices.")
        seen.add(index)
        transcript, grades = item.get("transcript"), item.get("evaluation_results")
        # Do not infer speakers from transcript_text or invent verdicts when a
        # provider did not emit structured transcript or post-run judgments.
        if not isinstance(transcript, list) or not 1 <= len(transcript) <= 100:
            raise Phase2Error("Voice Agents execution lacks a usable structured transcript.")
        if not isinstance(grades, list) or not 1 <= len(grades) <= 100:
            raise Phase2Error("Voice Agents execution lacks provider judge verdicts.")
        turns = []
        for turn in transcript:
            if not isinstance(turn, dict) or turn.get("role") not in ("user", "assistant"):
                raise Phase2Error("Voice Agents transcript contains an unsupported role.")
            turns.append({"role": turn["role"], "content": _safe_text(turn.get("content"), config, 4000)})
        verdicts = []
        for grade in grades:
            if not isinstance(grade, dict) or grade.get("verdict") not in ("Pass", "Fail"):
                raise Phase2Error("Voice Agents returned an unsupported judge verdict.")
            verdicts.append({"name": _safe_text(grade.get("name"), config, 300),
                             "verdict": grade["verdict"],
                             "reasoning": _safe_text(grade.get("reasoning"), config, 4000, allow_empty=True)})
        executions.append({"index": index, "turns": turns, "verdicts": verdicts})
    if sum(all(g["verdict"] == "Pass" for g in ex["verdicts"]) for ex in executions) != progress["total_pass"]:
        raise Phase2Error("Voice Agents judge verdicts and reported pass totals disagree.")
    return {**progress, "executions": sorted(executions, key=lambda item: item["index"]),
            "note": "Imported existing operator-identified synthetic Voice Agents test. "
                    "Pass/fail judgments are Sarvam's provider AI judge, not an independent SvaraTrace score. "
                    "No simulation, telephone call or external tool action was started."}


def import_voice_agent_test(*, client: httpx.Client | None = None) -> dict:
    """GET only: version-check the configured run, then fetch its one test case."""
    config = _config()
    headers = {"X-API-Key": config.api_key, "Accept": "application/json"}
    endpoint = config.run_endpoint
    with client_context(client) as session:
        body = request_json(session, "GET", endpoint, headers=headers, operation="Voice Agents run")
        progress = _progress(body, config)
        if progress["status"] != "completed":
            return {**progress, "note": "Run is not completed; no transcript or judge verdicts imported."}
        result = request_json(session, "GET", endpoint + "/test-cases/" + config.case,
                              headers=headers, operation="Voice Agents evidence")
    return _result(result, config, progress)
