"""Bounded, process-local live audio. No persisted provider audio or IDs."""
from collections import OrderedDict
from threading import Lock
from uuid import uuid4

audio_cache: OrderedDict[str, bytes] = OrderedDict()
_run_index: dict[str, str] = {}
_lock = Lock()


def remember_audio(run_id: str, audio: bytes) -> str:
    audio_id = uuid4().hex
    with _lock:
        audio_cache[audio_id] = audio
        _run_index[run_id] = audio_id
        while len(audio_cache) > 16:
            audio_cache.popitem(last=False)
        for key, value in list(_run_index.items()):
            if value not in audio_cache:
                _run_index.pop(key, None)
    return audio_id


def audio_by_id(audio_id: str) -> bytes | None:
    with _lock:
        return audio_cache.get(audio_id)


def audio_for_run(run_id: str) -> bytes | None:
    with _lock:
        audio_id = _run_index.get(run_id)
        return audio_cache.get(audio_id) if audio_id is not None else None
