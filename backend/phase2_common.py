"""Narrow transport helpers for explicitly selected Phase 2 evidence adapters."""
from contextlib import nullcontext
import re
from typing import Any

import httpx


class Phase2Error(ValueError):
    """Safe operator-facing error; never includes provider bodies or credentials."""


_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_MAX_RESPONSE_BYTES = 2_000_000


def valid_id(value: object) -> bool:
    return isinstance(value, str) and bool(_ID.fullmatch(value))


def require_id(value: object, label: str) -> str:
    if not valid_id(value):
        raise Phase2Error(f"Invalid or missing {label}.")
    return value


def client_context(client: httpx.Client | None):
    if client is not None:
        return nullcontext(client)
    return httpx.Client(timeout=httpx.Timeout(15.0, connect=5.0), follow_redirects=False, trust_env=False)


def request_json(client: httpx.Client, method: str, endpoint: str, *, headers: dict[str, str],
                 operation: str, expected: int = 200, retry_after: list[int] | None = None, **kwargs: Any) -> dict:
    """Never follow redirects or include untrusted upstream content in errors."""
    try:
        response = client.request(method, endpoint, headers=headers, follow_redirects=False, **kwargs)
    except httpx.HTTPError:
        message = "Provider request could not be completed."
        if method == "POST":
            message += " Submission may have happened; do not automatically submit again."
        raise Phase2Error(f"{operation}: {message}") from None
    if response.status_code != expected:
        status = response.status_code
        messages = {401: "Authentication was rejected.", 402: "Provider credits are insufficient.",
                    403: "Provider access was denied.", 404: "Configured evidence was not found.",
                    409: "Submission conflicts with an earlier request.",
                    429: "Provider rate limit reached; wait before retrying."}
        message = messages.get(status, "Provider returned an unexpected response.")
        if 300 <= status < 400:
            message = "Unexpected redirect refused."
        raise Phase2Error(f"{operation}: {message} (HTTP {status})")
    if retry_after is not None:
        value = response.headers.get("Retry-After", "")
        if value.isascii() and value.isdigit() and len(value) <= 6:
            retry_after[:] = [int(value)]
    if len(response.content) > _MAX_RESPONSE_BYTES:
        raise Phase2Error(f"{operation}: Provider response exceeds the local size limit.")
    try:
        body = response.json()
    except (ValueError, UnicodeError):
        raise Phase2Error(f"{operation}: Provider returned invalid JSON.") from None
    if not isinstance(body, dict):
        raise Phase2Error(f"{operation}: Provider returned an invalid object.")
    return body
