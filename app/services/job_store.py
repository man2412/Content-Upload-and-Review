"""
In-memory job store for tracking CSV upload progress.
In production, replace with Redis or a persistent store.
"""
import threading
import uuid
from datetime import datetime, timezone

_jobs: dict = {}
_lock = threading.Lock()


def create_job() -> str:
    job_id = str(uuid.uuid4())
    with _lock:
        _jobs[job_id] = {
            "id": job_id,
            "status": "pending",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "processed": 0,
            "failed": 0,
            "error": None,
        }
    return job_id


def update_job(job_id: str, **kwargs) -> None:
    with _lock:
        if job_id in _jobs:
            _jobs[job_id].update(kwargs)


def get_job(job_id: str) -> dict | None:
    with _lock:
        job = _jobs.get(job_id)
        return dict(job) if job else None
