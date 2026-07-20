from __future__ import annotations

import threading
import time
import uuid
from typing import Any, Callable, Optional

_LOCK = threading.Lock()
_JOBS: dict[str, dict[str, Any]] = {}
_TTL_SECONDS = 60 * 30


def _purge_old() -> None:
    now = time.time()
    dead = [jid for jid, job in _JOBS.items() if now - job.get("created_at", now) > _TTL_SECONDS]
    for jid in dead:
        _JOBS.pop(jid, None)


def create_job() -> str:
    with _LOCK:
        _purge_old()
        job_id = uuid.uuid4().hex
        _JOBS[job_id] = {
            "id": job_id,
            "status": "queued",
            "progress": 5,
            "message": "Queued",
            "result": None,
            "error": None,
            "created_at": time.time(),
        }
        return job_id


def update_job(job_id: str, **fields: Any) -> None:
    with _LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return
        job.update(fields)


def get_job(job_id: str) -> Optional[dict[str, Any]]:
    with _LOCK:
        _purge_old()
        job = _JOBS.get(job_id)
        if not job:
            return None
        return {
            "id": job["id"],
            "status": job["status"],
            "progress": job["progress"],
            "message": job.get("message") or "",
            "error": job.get("error"),
            "result": job.get("result"),
        }


def run_in_background(job_id: str, worker: Callable[[], dict[str, Any]]) -> None:
    def _target() -> None:
        try:
            update_job(job_id, status="running", progress=15, message="Reading PDF…")
            result = worker()
            update_job(
                job_id,
                status="done",
                progress=100,
                message="Done",
                result=result,
                error=None,
            )
        except Exception as exc:  # noqa: BLE001
            update_job(
                job_id,
                status="error",
                progress=100,
                message="Failed",
                error=str(exc),
            )

    threading.Thread(target=_target, daemon=True).start()
