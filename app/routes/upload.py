import os
import tempfile

from flask import Blueprint, current_app, request

from app.services.csv_processor import start_processing
from app.services.job_store import create_job, get_job
from app.utils.response import error_response, success_response

upload_bp = Blueprint("upload", __name__)


@upload_bp.route("/upload", methods=["POST"])
def upload_csv():
    """
    Upload a CSV file for background processing.

    Request: multipart/form-data with field `file` (CSV).
    Response 202: { "data": { "job_id": "..." }, "message": "..." }
    """
    if "file" not in request.files:
        return error_response("No file field in request. Send a multipart/form-data request with field 'file'.", 400)

    file = request.files["file"]

    if not file or not file.filename:
        return error_response("No file selected.", 400)

    if not file.filename.lower().endswith(".csv"):
        return error_response("Only CSV files are accepted.", 400)

    # Werkzeug automatically spools large uploads to disk; save explicitly for
    # background thread access after the request context is torn down.
    tmp = tempfile.NamedTemporaryFile(suffix=".csv", delete=False)
    try:
        file.save(tmp.name)
        tmp.close()
    except Exception as exc:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass
        return error_response(f"Failed to save uploaded file: {exc}", 500)

    job_id = create_job()
    # Pass the unwrapped app object so the background thread can push its own context
    start_processing(current_app._get_current_object(), job_id, tmp.name)

    return success_response(
        data={"job_id": job_id},
        message="CSV upload received. Processing started in the background.",
        status_code=202,
    )


@upload_bp.route("/jobs/<job_id>", methods=["GET"])
def job_status(job_id):
    """
    Poll the status of a CSV processing job.

    Response fields:
      status: pending | processing | completed | failed
      processed: number of rows successfully inserted
      failed: number of rows that could not be parsed
      error: set when status == failed
    """
    job = get_job(job_id)
    if job is None:
        return error_response("Job not found.", 404)
    return success_response(data=job)
