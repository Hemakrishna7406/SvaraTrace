"""Optional, single-workspace access gate. All state is process-local."""
from collections import OrderedDict, deque
from hashlib import pbkdf2_hmac, sha256
import hmac
import json
import os
import secrets
from threading import Lock
import time

from fastapi import APIRouter, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix="/api/auth")
COOKIE = "svaratrace_session"
SESSION_TTL = 8 * 60 * 60
MAX_SESSIONS = 64
MAX_LOGIN_BODY = 2048
PASSWORD_MAX_LENGTH = 256
ITERATIONS = 600_000
WINDOW_SECONDS = 60
GLOBAL_ATTEMPTS = 30
PER_CLIENT_ATTEMPTS = 5

_sessions: OrderedDict[str, float] = OrderedDict()
_attempts: OrderedDict[str, deque] = OrderedDict()
_global_attempts: deque = deque()
_lock = Lock()


def auth_required() -> bool:
    return bool(os.getenv("SVARATRACE_PASSWORD_HASH") or os.getenv("SVARATRACE_PASSWORD"))


def _secure_cookie() -> bool:
    return os.getenv("SVARATRACE_COOKIE_SECURE", "").lower() == "true"


def _digest(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def _session_key(request: Request) -> str | None:
    token = request.cookies.get(COOKIE)
    if not token or len(token) > 100:
        return None
    return _digest(token)


def _prune_sessions(now: float):
    for key, expiry in list(_sessions.items()):
        if expiry <= now:
            _sessions.pop(key, None)


def authenticated(request: Request) -> bool:
    if not auth_required():
        return True  # Open, no-cost fixture workspace.
    key = _session_key(request)
    if key is None:
        return False
    with _lock:
        _prune_sessions(time.monotonic())
        return key in _sessions


def require_workspace(request: Request):
    if not authenticated(request):
        raise HTTPException(401, "Sign in to access this workspace.")


def verify_origin(request: Request):
    """Reject browser cross-origin writes. API clients without Origin are OK.

    Configure PUBLIC_ORIGIN on TLS-terminating proxies so comparisons use the
    external app URL, not an untrusted X-Forwarded-* header.
    """
    origin = request.headers.get("origin")
    expected = os.getenv("SVARATRACE_PUBLIC_ORIGIN") or str(request.base_url)
    if origin and origin.rstrip("/") != expected.rstrip("/"):
        raise HTTPException(403, "Cross-origin request denied.")
    # Sec-Fetch-Site is defense-in-depth for browsers.
    if request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}:
        raise HTTPException(403, "Cross-origin request denied.")


def _reserve_login(request: Request):
    """Global and peer-IP rolling-window cap, bounded independently of proxy."""
    now = time.monotonic()
    peer = request.client.host if request.client else "unknown"
    with _lock:
        cutoff = now - WINDOW_SECONDS
        while _global_attempts and _global_attempts[0] <= cutoff:
            _global_attempts.popleft()
        for address, history in list(_attempts.items()):
            while history and history[0] <= cutoff:
                history.popleft()
            if not history:
                _attempts.pop(address, None)
        if len(_global_attempts) >= GLOBAL_ATTEMPTS:
            raise HTTPException(429, "Too many sign-in attempts. Try again shortly.", headers={"Retry-After": "60"})
        history = _attempts.get(peer)
        if history is not None and len(history) >= PER_CLIENT_ATTEMPTS:
            raise HTTPException(429, "Too many sign-in attempts. Try again shortly.", headers={"Retry-After": "60"})
        _global_attempts.append(now)
        if history is None:
            history = deque()
            _attempts[peer] = history
        history.append(now)


def _valid_password(password: str) -> bool:
    """The hash takes precedence. Invalid configuration fails closed."""
    configured_hash = os.getenv("SVARATRACE_PASSWORD_HASH", "")
    if configured_hash:
        try:
            scheme, iterations, salt_hex, digest_hex = configured_hash.split("$")
            if scheme != "pbkdf2_sha256" or int(iterations) != ITERATIONS:
                return False
            salt, expected = bytes.fromhex(salt_hex), bytes.fromhex(digest_hex)
            if len(salt) != 16 or len(expected) != 32:
                return False
        except ValueError:
            return False
        actual = pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
        return hmac.compare_digest(actual, expected)
    configured = os.getenv("SVARATRACE_PASSWORD", "")
    if not 12 <= len(configured) <= PASSWORD_MAX_LENGTH:
        return False
    # Hash both strings to compare fixed-length byte sequences.
    return hmac.compare_digest(sha256(password.encode("utf-8")).digest(), sha256(configured.encode("utf-8")).digest())


async def _read_password(request: Request) -> str:
    """Limit request size and avoid framework validation echoing the secret."""
    if not request.headers.get("content-type", "").split(";")[0].strip().lower() == "application/json":
        raise HTTPException(400, "Invalid sign-in request.")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_LOGIN_BODY:
            raise HTTPException(413, "Sign-in request too large.")
        raw.extend(chunk)
    try:
        body = json.loads(raw)
        value = body.get("password") if isinstance(body, dict) and set(body) == {"password"} else None
        if not isinstance(value, str) or not 1 <= len(value) <= PASSWORD_MAX_LENGTH:
            raise ValueError()
        value.encode("utf-8")  # Reject lone surrogate codepoints safely.
    except (ValueError, UnicodeError):
        raise HTTPException(400, "Invalid sign-in request.") from None
    return value


def _session_payload(request: Request) -> dict:
    return {"authenticated": authenticated(request), "required": auth_required()}


@router.get("/session")
def session(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return _session_payload(request)


@router.post("/login")
async def login(request: Request, response: Response):
    verify_origin(request)
    response.headers["Cache-Control"] = "no-store"
    if not auth_required():
        return {"authenticated": True, "required": False}
    _reserve_login(request)
    password = await _read_password(request)
    if not await run_in_threadpool(_valid_password, password):
        raise HTTPException(401, "Incorrect workspace password.", headers={"Cache-Control": "no-store"})

    token = secrets.token_urlsafe(32)
    old_key = _session_key(request)
    with _lock:
        now = time.monotonic()
        _prune_sessions(now)
        if old_key is not None:
            _sessions.pop(old_key, None)
        _sessions[_digest(token)] = now + SESSION_TTL
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    response.set_cookie(COOKIE, token, httponly=True, secure=_secure_cookie(),
                        samesite="strict", max_age=SESSION_TTL, path="/")
    return {"authenticated": True, "required": True}


@router.post("/logout")
def logout(request: Request, response: Response):
    verify_origin(request)
    key = _session_key(request)
    if key is not None:
        with _lock:
            _sessions.pop(key, None)
    response.delete_cookie(COOKIE, path="/", httponly=True, secure=_secure_cookie(), samesite="strict")
    response.headers["Cache-Control"] = "no-store"
    return {"authenticated": not auth_required(), "required": auth_required()}


if __name__ == "__main__":
    from getpass import getpass
    secret = getpass("New workspace password (12–256 characters): ")
    if not 12 <= len(secret) <= PASSWORD_MAX_LENGTH:
        raise SystemExit("Choose a password of 12–256 characters.")
    salt = secrets.token_bytes(16)
    digest = pbkdf2_hmac("sha256", secret.encode("utf-8"), salt, ITERATIONS)
    print(f"SVARATRACE_PASSWORD_HASH=pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}")
