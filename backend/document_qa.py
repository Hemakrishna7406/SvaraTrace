"""Document AI QA: one immutable, synthetic page and a bounded read-only resume.

No arbitrary files, URLs, user documents, or stored provider credentials. The web
layer must authorize a live submission once and bind returned job IDs to local
handles; a resume must only use one of those server-owned IDs.
"""
from __future__ import annotations

import json
import math
import time
import uuid
from typing import Any

import httpx

from .phase2_common import Phase2Error, client_context, request_json, require_id

_BASE = "https://api.sarvam.ai/doc-ai/v1/job"
MODEL = "sarvam-vision-v1"
CASE_ID = "document-invoice-en-01"
_FILENAME = "svaratrace-synthetic-invoice.pdf"
_EXPECTED = {
    "invoice_number": "ST-QA-1042",
    "invoice_date": "2026-12-25",
    "buyer": "Demo Buyer",
    "total_inr": 1180,
}
_DESCRIPTIONS = {
    "invoice_number": "Invoice number exactly as printed (including hyphens).",
    "invoice_date": "Invoice date in the printed ISO YYYY-MM-DD format.",
    "buyer": "Buyer name exactly as printed.",
    "total_inr": "Total payable in INR, as a whole number, excluding the currency label.",
}
_STATES = {"pending", "running", "completed", "partially_completed", "failed", "rejected"}


def document_case() -> dict:
    return {
        "id": CASE_ID, "language": "English", "language_code": "en-IN",
        "title": "Synthetic invoice field extraction",
        "input": "One fictional invoice for Demo Buyer: ST-QA-1042, 2026-12-25, total INR 1180. No real customer data.",
        "expected": dict(_EXPECTED), "model": MODEL, "estimated_cost_inr": 1.0,
    }


def document_schema() -> dict:
    return {"type": "object", "properties": {
        name: {"type": "integer" if isinstance(value, int) else "string", "description": _DESCRIPTIONS[name]}
        for name, value in _EXPECTED.items()
    }}


def document_fixture() -> bytes:
    """Deterministic, valid one-page PDF using standard PDF Type 1 Helvetica."""
    lines = [
        ("SvaraTrace synthetic invoice", 22, 62, 730),
        ("TEST DATA ONLY - not a real invoice", 13, 62, 698),
        ("Invoice number: " + _EXPECTED["invoice_number"], 15, 62, 650),
        ("Invoice date: " + _EXPECTED["invoice_date"], 15, 62, 617),
        ("Buyer: " + _EXPECTED["buyer"], 15, 62, 584),
        ("Subtotal: INR 1000", 15, 62, 518),
        ("Tax: INR 180", 15, 62, 485),
        ("Total payable: INR " + str(_EXPECTED["total_inr"]), 18, 62, 433),
    ]
    def pdf_text(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = "".join(f"BT /F1 {size} Tf 1 0 0 1 {x} {y} Tm ({pdf_text(text)}) Tj ET\n"
                     for text, size, x, y in lines).encode("ascii")
    bodies = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"endstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for n, body in enumerate(bodies, 1):
        offsets.append(len(pdf))
        pdf.extend(f"{n} 0 obj\n".encode("ascii") + body + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    return bytes(pdf)


def _headers(api_key: str) -> dict[str, str]:
    if not isinstance(api_key, str) or not api_key.strip() or "\r" in api_key or "\n" in api_key:
        raise Phase2Error("Server-side Sarvam API key is not configured.")
    return {"api-subscription-key": api_key.strip(), "Accept": "application/json"}


def _state(body: dict, job_id: str | None = None) -> dict:
    received = require_id(body.get("job_id"), "Document AI job ID")
    status = body.get("status")
    if (job_id is not None and received != job_id) or not isinstance(status, str) or status not in _STATES:
        raise Phase2Error("Document AI returned mismatched or invalid job status.")
    return {"case_id": CASE_ID, "model": MODEL, "job_id": received, "status": status}


def submit_document(api_key: str, *, client: httpx.Client | None = None,
                    idempotency_key: str | None = None) -> dict:
    """Create one job. No automatic retry, even if the submission is ambiguous."""
    headers = _headers(api_key)
    headers["Idempotency-Key"] = require_id(idempotency_key or uuid.uuid4().hex, "submission key")
    with client_context(client) as session:
        body = request_json(session, "POST", _BASE + "/extract", headers=headers,
                            operation="Document AI submission", expected=201,
                            files={"file": (_FILENAME, document_fixture(), "application/pdf")},
                            data={"schema": json.dumps(document_schema(), separators=(",", ":")),
                                  "mode": "basic", "output_format": "json", "language": "en-IN", "model": MODEL})
    return _state(body)


def _number(value: object) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _usage(body: dict, *, complete: bool) -> dict[str, int]:
    usage = body.get("usage")
    keys = ("pages_total", "pages_processed", "pages_succeeded", "pages_failed")
    if not isinstance(usage, dict) or any(type(usage.get(k)) is not int or not 0 <= usage[k] <= 1 for k in keys):
        raise Phase2Error("Document AI returned invalid single-page usage.")
    info = {key: usage[key] for key in keys}
    if (info["pages_total"] != 1 or info["pages_succeeded"] + info["pages_failed"] != info["pages_processed"]
            or (complete and (info["pages_succeeded"] != 1 or info["pages_failed"] != 0))):
        raise Phase2Error("Document AI returned inconsistent single-page usage.")
    return info


def _source(item: object) -> dict:
    if not isinstance(item, dict) or type(item.get("page_num")) is not int or item["page_num"] != 1:
        raise Phase2Error("Document AI returned an invalid source page.")
    if item.get("filename") != _FILENAME:
        raise Phase2Error("Document AI returned a source outside the synthetic test document.")
    # Both official box names describe normalized coordinates. Never return URLs,
    # document IDs or other upstream source fields.
    box = item.get("bbox_norm", item.get("region_norm"))
    if (not isinstance(box, list) or len(box) != 4 or
            not all(_number(v) and 0 <= v <= 1 for v in box) or box[0] > box[2] or box[1] > box[3]):
        raise Phase2Error("Document AI returned invalid source coordinates.")
    return {"page": 1, "bbox": list(box)}


def _result(body: dict, progress: dict, api_key: str) -> dict:
    if (body.get("type") != "extract" or body.get("job_id") != progress["job_id"]
            or body.get("status") != progress["status"]):
        raise Phase2Error("Document AI returned mismatched extraction evidence.")
    complete = progress["status"] == "completed"
    usage = _usage(body, complete=complete)
    values, annotations = body.get("result"), body.get("annotations")
    if (not isinstance(values, dict) or not isinstance(annotations, dict) or
            set(values) != set(_EXPECTED) or set(annotations) != set(_EXPECTED)):
        raise Phase2Error("Document AI returned an unexpected extraction schema.")
    fields: list[dict[str, Any]] = []
    for field, expected in _EXPECTED.items():
        observed = values[field]
        # Null means field not found; bool must never compare equal to integer.
        if observed is not None:
            if type(expected) is int and type(observed) is not int:
                raise Phase2Error("Document AI returned an invalid numeric field.")
            if type(expected) is str and (not isinstance(observed, str) or len(observed) > 300):
                raise Phase2Error("Document AI returned an invalid text field.")
            if isinstance(observed, str) and api_key.strip() in observed:
                raise Phase2Error("Document AI evidence contained an unexpected credential.")
        annotation = annotations[field]
        if not isinstance(annotation, dict):
            raise Phase2Error("Document AI returned invalid field annotations.")
        confidence, sources = annotation.get("confidence"), annotation.get("sources")
        if (not _number(confidence) or not 0 <= confidence <= 1 or
                not isinstance(sources, list) or len(sources) > 16 or
                (observed is None and (confidence != 0 or sources))):
            raise Phase2Error("Document AI returned invalid field confidence or sources.")
        fields.append({"field": field, "expected": expected, "observed": observed,
                       "matched": observed == expected, "confidence": confidence,
                       "sources": [_source(source) for source in sources]})
    return {**progress, "fields": fields, "matched": sum(row["matched"] for row in fields),
            "total": len(fields), "usage": usage,
            "note": "Exact typed field comparison on one synthetic English invoice only. "
                    "Provider confidence is not an independent accuracy score."
                    + (" Partial provider result; not a completed evaluation." if not complete else "")}


def read_document(api_key: str, job_id: str, *, client: httpx.Client | None = None,
                  max_polls: int = 1, poll_interval: float = 2.0) -> dict:
    """Read one trusted job (one poll by default); never submit or follow URLs."""
    job_id = require_id(job_id, "Document AI job ID")
    headers = _headers(api_key)
    if type(max_polls) is not int or not 1 <= max_polls <= 30:
        raise Phase2Error("Invalid document polling cap.")
    if not _number(poll_interval) or poll_interval < 2:
        raise Phase2Error("Invalid document polling interval.")
    deadline = time.monotonic() + 90
    with client_context(client) as session:
        for attempt in range(max_polls):
            retry: list[int] = []
            body = request_json(session, "GET", _BASE + f"/{job_id}/status", headers=headers,
                                operation="Document AI status", retry_after=retry)
            progress = _state(body, job_id)
            if body.get("pipeline") not in (None, "extract") or body.get("type") not in (None, "extract"):
                raise Phase2Error("Document AI returned a different operation.")
            if progress["status"] in ("completed", "partially_completed"):
                result = request_json(session, "GET", _BASE + f"/{job_id}/results", headers=headers,
                                      operation="Document AI evidence")
                return _result(result, progress, api_key)
            if progress["status"] in ("failed", "rejected"):
                return {**progress, "note": "Provider job did not complete. No extraction score is available."}
            wait = max(poll_interval, retry[0] if retry else 0)
            if attempt + 1 == max_polls or time.monotonic() + wait >= deadline:
                return {**progress, "retry_after": wait, "note": "Provider job is still pending. Check this existing job later; do not resubmit."}
            time.sleep(wait)
    raise Phase2Error("Document AI polling ended without a status.")
