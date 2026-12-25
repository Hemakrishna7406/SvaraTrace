"""Operator-run, bounded local validation of SvaraTrace's six optional products.

Run the local server first, configure its own private .env, then invoke this
script from the repository root. It never reads .env or calls Sarvam directly.
It prompts once before spending and saves only redacted local results in runs/.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import getpass
import http.cookiejar
import json
import math
from pathlib import Path
import re
import socket
import sys
import time
import urllib.error
import urllib.request
from uuid import uuid4

CASE_ID = "ta-01"  # Curated, native-script Tamil (not code-mixed).
ID = re.compile(r"^[a-f0-9]{32}$")
REQUIRED = ("live_available", "analysis_available", "translation_available", "prism_available",
            "dictate_available", "document_available", "voice_agents_available")
MAX_RESPONSE = 8 * 1024 * 1024


class ValidationStop(RuntimeError):
    """Fixed, safe output; never contains request bodies, keys, or provider messages."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class LocalClient:
    def __init__(self, port: int):
        if not 1 <= port <= 65535:
            raise ValueError("Invalid local port.")
        self.base = f"http://127.0.0.1:{port}"
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect(),
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
        )

    def request(self, path: str, *, method: str = "GET", body=None, timeout: int = 20) -> dict:
        if not path.startswith("/api/") or "//" in path or "://" in path:
            raise ValidationStop("Rejected unexpected local API path.")
        headers = {"Accept": "application/json"}
        if method == "POST":
            headers["Origin"] = self.base
        data = None if body is None else json.dumps(body).encode("utf-8")
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with self.opener.open(request, timeout=timeout) as response:
                raw = response.read(MAX_RESPONSE + 1)
        except urllib.error.HTTPError as exc:
            # Detect a provider auth/quota failure in the server's sanitized error,
            # but do not print the body or provider identifiers.
            status = exc.code
            try:
                payload = json.loads(exc.read(8192))
                detail = payload.get("detail", "") if isinstance(payload, dict) else ""
                match = re.search(r"HTTP\s+(401|402|403|429)", detail) if isinstance(detail, str) else None
                if status == 502 and match:
                    status = int(match.group(1))
            except (ValueError, OSError):
                pass
            finally:
                exc.close()
            category = "authentication/access" if status in (401, 403) else "quota/rate limit" if status in (402, 429) else "request"
            extra = " A provider submission may exist; do not resubmit blindly." if method == "POST" else ""
            raise ValidationStop(f"{category} failed (HTTP {status}). No retry was attempted.{extra}") from None
        except (urllib.error.URLError, TimeoutError, socket.timeout, OSError):
            extra = " Outcome may be ambiguous; inspect local/provider state and credits before repeating any POST." if method == "POST" else ""
            raise ValidationStop("Local API connection failed or timed out." + extra) from None
        if len(raw) > MAX_RESPONSE:
            raise ValidationStop("Local API response exceeded the validation size limit.")
        try:
            payload = json.loads(raw)
        except ValueError:
            raise ValidationStop("Local API returned invalid JSON; do not retry automatically.") from None
        if not isinstance(payload, dict):
            raise ValidationStop("Local API returned an unexpected response.")
        return payload

    def authenticate(self, password_prompt=getpass.getpass):
        session = self.request("/api/auth/session")
        if session.get("required") is not True:
            raise ValidationStop("Workspace authentication is not configured. Configure a password/hash and restart.")
        if session.get("authenticated") is not True:
            secret = password_prompt("Workspace password (not Sarvam API key): ")
            try:
                response = self.request("/api/auth/login", method="POST", body={"password": secret})
            finally:
                del secret
            if response.get("authenticated") is not True:
                raise ValidationStop("Workspace sign-in did not complete.")


def require(condition, message):
    if not condition:
        raise ValidationStop(message)


def finite_number(value):
    return type(value) in (float, int) and math.isfinite(value) and value >= 0


def score(data):
    wer, checks = data.get("wer"), data.get("entity_checks")
    require(finite_number(wer) and isinstance(checks, list), "Invalid deterministic score returned.")
    require(all(isinstance(item, dict) and type(item.get("matched")) is bool for item in checks),
            "Invalid critical-entity result returned.")
    return {"wer": wer, "entities_matched": sum(item["matched"] for item in checks), "entities_total": len(checks)}


def add(rows, product, outcome, model, metrics=None):
    rows.append({"product": product, "outcome": outcome, "model": model, "metrics": metrics or {}})


def document_summary(data):
    status = data.get("status")
    require(status in {"pending", "queued", "running", "processing", "created", "submitted", "completed",
                       "partially_completed", "failed", "rejected", "cancelled", "in_progress"},
            "Document AI returned an unrecognized job status.")
    metrics = {}
    if status in ("completed", "partially_completed") and isinstance(data.get("fields"), list):
        matched, total = data.get("matched"), data.get("total")
        require(type(matched) is int and type(total) is int and 0 <= matched <= total and total > 0,
                "Document AI field counts were invalid.")
        require(len(data["fields"]) == total, "Document AI field evidence count was invalid.")
        metrics = {"fields_matched": matched, "fields_total": total}
    return status, metrics


def read_status(client, handle, checks, pause=time.sleep):
    """Explicit bounded status-only calls. Never submit/retry a document here."""
    require(isinstance(handle, str) and ID.fullmatch(handle), "Invalid local document handle.")
    require(type(checks) is int and 1 <= checks <= 3, "Document status check count must be 1–3.")
    current = None
    for i in range(checks):
        current = client.request(f"/api/suites/document/{handle}/status", method="POST", timeout=120)
        require(current.get("job_handle") == handle, "Document status did not match the local handle.")
        status, metrics = document_summary(current)
        if status in {"completed", "partially_completed", "failed", "rejected", "cancelled"}:
            break
        if i + 1 < checks:
            wait = current.get("retry_after")
            pause(min(30, max(2, float(wait))) if finite_number(wait) else 5)
    return current


def run_validation(client, report, *, model="pro", document_checks=1, confirm=input,
                   password_prompt=getpass.getpass, pause=time.sleep):
    """Single confirmed live sequence. Every error stops further provider requests."""
    rows = report["results"]
    handle = None
    stage = "preflight"
    try:
        require(model in ("flash", "pro"), "Explicit speech model selection is invalid.")
        require(type(document_checks) is int and 1 <= document_checks <= 3, "Document status check count must be 1–3.")
        health = client.request("/api/health")
        required = REQUIRED + (("pro_available",) if model == "pro" else ())
        missing = [flag for flag in required if health.get(flag) is not True]
        require(not missing, "Server is not configured for all requested actions: " + ", ".join(missing))
        client.authenticate(password_prompt)
        catalog = client.request("/api/cases").get("cases", [])
        case = next((item for item in catalog if item.get("id") == CASE_ID), None)
        require(case is not None and case.get("language_code") == "ta-IN" and case.get("code_mixed") is False
                and case.get("pro_only") is False, "Native Tamil validation case not found.")
        suites = client.request("/api/suites")
        require(suites.get("document", {}).get("available") is True and suites.get("voice_agents", {}).get("available") is True,
                "Document/Voice Agents suite configuration is incomplete.")
        print("Ready: one " + model.upper() + " Tamil Bulbul→Saaras run (2 calls), one 105B call,")
        print("one native Translate pair (up to 2 calls), one Prism call, one Dictate call,")
        print("one synthetic Document AI submission and up to", document_checks, "status checks,")
        print("plus one read-only import of an existing synthetic Voice Agents test. No real call starts.")
        print("Provider credits may be charged even on failures. No automatic paid retries or fallback.")
        if confirm("Type RUN to authorize this bounded live validation: ").strip() != "RUN":
            report["status"] = "cancelled"
            return None
        stage = "Bulbul/Saaras"
        speech = client.request("/api/runs", method="POST",
            body={"case_id": CASE_ID, "mode": "live", "tts_model": model}, timeout=240)
        run_id = speech.get("run_id")
        require(isinstance(run_id, str) and ID.fullmatch(run_id) and speech.get("case_id") == CASE_ID
                and speech.get("mode") == "live" and speech.get("tts_model") == model
                and speech.get("model") == f"bulbul:v4-{model} → saaras:v4"
                and speech.get("history_saved") is True
                and isinstance(speech.get("audio_url"), str) and speech["audio_url"].startswith("/api/audio/")
                and finite_number(speech.get("latency_ms")),
                "Speech run did not return eligible saved live evidence with current audio.")
        speech_score = score(speech)
        speech_score["latency_ms"] = speech["latency_ms"]
        add(rows, stage, "completed", speech["model"], speech_score)
        print("Completed:", stage)

        for action, product, expected_model in (
            ("analysis", "Sarvam 105B", "sarvam-105b"),
            ("translation", "Sarvam Translate", "sarvam-translate:v1"),
            ("prism", "Sarvam Prism", "sarvam-prism"),
            ("dictate", "Sarvam Dictate", "dictate-v1-2026-11-04"),
        ):
            stage = product
            wrapper = client.request(f"/api/runs/{run_id}/advisory/{action}", method="POST", timeout=180)
            result = wrapper.get("result")
            require(wrapper.get("run_id") == run_id and wrapper.get("action") == action
                    and wrapper.get("advisory") is True and isinstance(result, dict)
                    and result.get("model") == expected_model, "Advisory did not match the current live run/model.")
            status = result.get("status")
            require(status == "completed" or (action == "dictate" and status == "degraded"),
                    "Requested product did not return completed evidence.")
            if action == "analysis":
                require(isinstance(result.get("summary"), str) and result["summary"].strip()
                        and isinstance(result.get("differences"), list) and isinstance(result.get("next_steps"), list),
                        "105B advisory response was invalid.")
                metrics = {"observations": len(result["differences"]), "manual_steps": len(result["next_steps"])}
            elif action == "translation":
                require(result.get("source_language_code") == "ta-IN" and result.get("target_language_code") == "en-IN"
                        and isinstance(result.get("reference_translation"), str)
                        and isinstance(result.get("transcript_translation"), str), "Native translation pair was invalid.")
                metrics = {"reference_translation_returned": bool(result["reference_translation"].strip()),
                           "transcript_translation_returned": bool(result["transcript_translation"].strip()),
                           "empty_observed_no_second_translation_call": not bool(result["transcript_translation"].strip())}
            elif action == "prism":
                meaning, critical = result.get("meaning_agreement", {}), result.get("critical_meaning", {})
                require(meaning.get("choice") in {"equivalent","partial","different","uncertain"}
                    and critical.get("choice") in {"preserved","changed","not_applicable","uncertain"}
                    and all(finite_number(item.get("confidence")) and item["confidence"] <= 1 for item in (meaning,critical)),
                    "Prism typed decision was invalid.")
                metrics = {"meaning_choice": meaning["choice"], "meaning_provider_confidence": meaning["confidence"],
                           "critical_choice": critical["choice"], "critical_provider_confidence": critical["confidence"]}
            else:
                metrics = {"raw": score(result.get("raw_score", {})), "finished": score(result.get("finished_score", {}))}
                metrics["degraded"] = status == "degraded"
            add(rows, product, status, expected_model, metrics)
            print(status + ":", product)

        stage = "Document AI"
        doc = client.request("/api/suites/document/submit", method="POST", timeout=180)
        handle = doc.get("job_handle")
        require(isinstance(handle, str) and ID.fullmatch(handle), "Document submission handle invalid; inspect provider before resubmitting.")
        status, metrics = document_summary(doc)
        # Even a completed submit can lack fields; explicitly request status/results.
        if status not in {"failed","rejected","cancelled"}:
            doc = read_status(client, handle, document_checks, pause)
            status, metrics = document_summary(doc)
        if status in {"completed", "partially_completed"}:
            require("fields_total" in metrics, "Completed document job has no validated field evidence.")
        add(rows, stage, status, "sarvam-vision-v1", metrics)
        print(status + ":", stage)
        if status in {"completed", "partially_completed", "failed", "rejected", "cancelled"}:
            handle = None

        stage = "Voice Agents (read-only)"
        voice = client.request("/api/suites/voice-agents/import", method="POST", timeout=120)
        status = voice.get("status")
        require(status in {"created","running","completed","failed"} and voice.get("scope") == "test_case",
                "Synthetic Voice Agents test evidence was invalid.")
        total, completed, passed = (voice.get("total_executions"), voice.get("completed_executions"), voice.get("total_pass"))
        require(all(type(n) is int for n in (total,completed,passed)) and 0 <= passed <= completed <= total
                and (status != "completed" or completed == total),
                "Voice Agents execution counters were inconsistent.")
        add(rows, stage, status, "Sarvam Voice Agents", {"executions": total, "completed": completed, "provider_pass": passed})
        print(status + ":", stage)
        report["status"] = "completed" if all(row["outcome"] == "completed" for row in rows) else "completed_with_noncompleted_results"
    except ValidationStop as exc:
        report["status"] = "stopped"
        report["stopped_at"] = stage
        report["reason"] = str(exc)
        if stage != "preflight":
            add(rows, stage, "stopped", "", {})
        if stage == "Document AI" and handle is None:
            report["reason"] += " Inspect the provider job list before submitting another document."
    except (TypeError, AttributeError, KeyError, ValueError):
        report["status"] = "stopped"
        report["stopped_at"] = stage
        report["reason"] = "Unexpected local API response. No further provider requests were attempted."
        if stage != "preflight":
            add(rows, stage, "stopped", "", {})
    return handle


def save_report(report):
    directory = Path("runs")
    directory.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    base = directory / ("product-validation-" + stamp)
    json_path, csv_path = base.with_suffix(".json"), base.with_suffix(".csv")
    with json_path.open("x", encoding="utf-8") as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
    with csv_path.open("x", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=["product","outcome","model","metrics"])
        writer.writeheader()
        for row in report["results"]:
            writer.writerow({**row, "metrics": json.dumps(row["metrics"], ensure_ascii=False, separators=(",",":"))})
    print("Redacted local reports:", json_path, "and", csv_path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--model", choices=("flash","pro"), default="pro", help="Explicit model, no fallback.")
    parser.add_argument("--document-checks", type=int, choices=(1,2,3), default=1,
                        help="Explicit bounded status checks for the single submitted document; no resubmission.")
    parser.add_argument("--document-handle", help="Status-only resume of a known LOCAL document handle (same running server).")
    args = parser.parse_args(argv)
    report = {"started_at": datetime.now(timezone.utc).isoformat(), "status":"started",
              "case_id": CASE_ID, "results": [],
              "note":"Redacted local provider-operation evidence, not a quality benchmark or proof of naturalness. No raw transcripts, audio URLs, provider request IDs, or credentials included."}
    handle = None
    try:
        client = LocalClient(args.port)
        if args.document_handle:
            client.authenticate()
            require(client.request("/api/health").get("document_available") is True, "Document AI disabled.")
            handle = args.document_handle
            result = read_status(client, handle, args.document_checks)
            status, metrics = document_summary(result)
            if status in {"completed", "partially_completed"}:
                require("fields_total" in metrics, "Completed document job has no validated field evidence.")
            add(report["results"], "Document AI", status, "sarvam-vision-v1", metrics)
            report["status"] = "completed" if status == "completed" else "completed_with_noncompleted_results"
            if status in {"completed","partially_completed","failed","rejected","cancelled"}:
                handle = None
        else:
            handle = run_validation(client, report, model=args.model, document_checks=args.document_checks)
    except (ValidationStop, ValueError) as exc:
        report["status"] = "stopped"
        report["reason"] = str(exc)
    except (TypeError, AttributeError, KeyError):
        report["status"] = "stopped"
        report["reason"] = "Unexpected local API response; no further requests were attempted."
    except KeyboardInterrupt:
        report["status"] = "stopped"
        report["reason"] = "Interrupted. Do not blindly repeat a provider operation; check current history, jobs and credits."
    finally:
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        save_report(report)
    print("Overall:", report["status"])
    if report.get("reason"):
        print(report["reason"])
    if handle:
        print("Pending local document handle (keep private):", handle)
        print("To check status without resubmitting: py scripts/verify_local_products.py --port", args.port,
              "--document-handle", handle)
    return 1 if report["status"] == "stopped" else 0


if __name__ == "__main__":
    raise SystemExit(main())
