"""
Streaming CSV processor for large files (up to 1 GB).
Reads the file in a background thread, inserts records to MongoDB in batches.
"""
import ast
import csv
import os
import threading
from datetime import datetime, timezone

from app.extensions import mongo
from app.services.job_store import update_job

BATCH_SIZE = 1000


def start_processing(app, job_id: str, file_path: str) -> None:
    """Spawn a daemon thread to process the CSV outside the request lifecycle."""
    thread = threading.Thread(
        target=_run_with_context,
        args=(app, job_id, file_path),
        daemon=True,
    )
    thread.start()


def _run_with_context(app, job_id: str, file_path: str) -> None:
    with app.app_context():
        _process(job_id, file_path)


def _process(job_id: str, file_path: str) -> None:
    update_job(job_id, status="processing", started_at=datetime.now(timezone.utc).isoformat())
    processed = 0
    failed = 0
    batch: list[dict] = []

    try:
        with open(file_path, encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                try:
                    doc = _parse_row(row)
                    batch.append(doc)
                except Exception:
                    failed += 1
                    continue

                if len(batch) >= BATCH_SIZE:
                    mongo.db.movies.insert_many(batch, ordered=False)
                    processed += len(batch)
                    batch = []
                    update_job(job_id, processed=processed, failed=failed)

        if batch:
            mongo.db.movies.insert_many(batch, ordered=False)
            processed += len(batch)

        update_job(
            job_id,
            status="completed",
            processed=processed,
            failed=failed,
            completed_at=datetime.now(timezone.utc).isoformat(),
        )

    except Exception as exc:
        update_job(job_id, status="failed", error=str(exc))

    finally:
        try:
            os.unlink(file_path)
        except OSError:
            pass


def _parse_row(row: dict) -> dict:
    release_date = None
    release_year = None
    raw_date = (row.get("release_date") or "").strip()
    if raw_date:
        try:
            release_date = datetime.strptime(raw_date, "%Y-%m-%d")
            release_year = release_date.year
        except ValueError:
            pass

    languages = _parse_languages(row.get("languages", ""))

    return {
        "budget": _to_float(row.get("budget")),
        "homepage": row.get("homepage") or None,
        "original_language": row.get("original_language") or None,
        "original_title": row.get("original_title") or None,
        "overview": row.get("overview") or None,
        "release_date": release_date,
        "release_year": release_year,
        "revenue": _to_float(row.get("revenue")),
        "runtime": _to_int(row.get("runtime")),
        "status": row.get("status") or None,
        "title": row.get("title") or None,
        "vote_average": _to_float(row.get("vote_average")),
        "vote_count": _to_int(row.get("vote_count")),
        "production_company_id": _to_int(row.get("production_company_id")),
        "genre_id": _to_int(row.get("genre_id")),
        "languages": languages,
    }


def _parse_languages(raw: str) -> list[str]:
    raw = (raw or "").strip()
    if not raw:
        return []
    try:
        parsed = ast.literal_eval(raw)
        if isinstance(parsed, list):
            return [str(lang).strip() for lang in parsed]
    except (ValueError, SyntaxError):
        pass
    return [raw] if raw else []


def _to_float(val) -> float | None:
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _to_int(val) -> int | None:
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return None
