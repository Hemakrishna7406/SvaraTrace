"""Private, bounded SQLite evidence store. Audio and provider IDs are not persisted."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3

from .cases import CASE_BY_ID

DEFAULT_PATH = Path(__file__).resolve().parents[1] / "runs" / "history.sqlite3"
MAX_ROWS = 200
READ_LIMIT = 100


def history_path() -> Path:
    return Path(os.getenv("SVARATRACE_HISTORY_PATH") or DEFAULT_PATH).expanduser()


def _connect(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Create a private file where supported; another worker may win the race.
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
    except FileExistsError:
        pass
    return sqlite3.connect(path, timeout=5.0)


def _schema(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS evidence (
        run_id TEXT PRIMARY KEY,
        created_at TEXT NOT NULL,
        mode TEXT NOT NULL CHECK(mode IN ('fixture','live')),
        payload TEXT NOT NULL
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_evidence_time ON evidence(created_at DESC, run_id DESC)")


def record_run(result: dict, *, path: Path | None = None) -> None:
    """Persist only the bounded curated test evidence; omit transient/provider-private metadata."""
    case = CASE_BY_ID.get(result.get("case_id"))
    if case is None or result.get("reference") != case.reference:
        raise ValueError("Only curated-case evidence may be saved")
    safe = {key: result[key] for key in (
        "run_id", "created_at", "case_id", "mode", "model", "reference", "transcript",
        "wer", "entity_checks", "latency_ms", "notes", "tts_model", "speaker", "expected_affect",
    )}
    safe.update({"language_code": case.language_code, "base_language": case.base_language, "code_mixed": case.code_mixed,
                 "audio_url": None, "request_ids": {}, "warnings": [], "history_saved": True})
    payload = json.dumps(safe, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    # A pathological provider transcript should not fill local storage.
    if len(payload.encode("utf-8")) > 32_768:
        raise ValueError("Evidence exceeds storage size limit")
    with closing(_connect(path if path is not None else history_path())) as conn:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            _schema(conn)
            conn.execute("INSERT INTO evidence(run_id, created_at, mode, payload) VALUES (?, ?, ?, ?)",
                         (safe["run_id"], safe["created_at"], safe["mode"], payload))
            conn.execute("""DELETE FROM evidence WHERE run_id IN (
                SELECT run_id FROM evidence ORDER BY created_at DESC, run_id DESC LIMIT -1 OFFSET ?
            )""", (MAX_ROWS,))


def read_runs(*, include_live: bool, path: Path | None = None, limit: int = READ_LIMIT) -> list[dict]:
    """Read newest first. Without authenticated access, never return live records."""
    selected = path if path is not None else history_path()
    if not selected.is_file():
        return []
    where = "" if include_live else " WHERE mode = 'fixture'"
    with closing(sqlite3.connect(selected, timeout=5.0)) as conn:
        # A new file may be empty if another operation just created it.
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='evidence'").fetchone() is None:
            return []
        rows = conn.execute("SELECT payload FROM evidence" + where +
                            " ORDER BY created_at DESC, run_id DESC LIMIT ?",
                            (max(1, min(MAX_ROWS, limit)),)).fetchall()
    runs = [json.loads(row[0]) for row in rows]
    for run in runs:
        case = CASE_BY_ID.get(run.get("case_id"))
        if case is not None:
            run.setdefault("language_code", case.language_code)
            run.setdefault("base_language", case.base_language)
            run.setdefault("code_mixed", case.code_mixed)
    return runs


def read_live_run(run_id: str, *, path: Path | None = None) -> dict | None:
    """Fetch exactly one previously stored live record; no fixture fallback."""
    selected = path if path is not None else history_path()
    if not selected.is_file():
        return None
    with closing(sqlite3.connect(selected, timeout=5.0)) as conn:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='evidence'").fetchone() is None:
            return None
        row = conn.execute("SELECT payload FROM evidence WHERE run_id = ? AND mode = 'live'", (run_id,)).fetchone()
    if row is None:
        return None
    result = json.loads(row[0])
    return result if isinstance(result, dict) else None
