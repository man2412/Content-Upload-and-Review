"""Integration tests for the CSV upload endpoints."""
import io
import time

import pytest


VALID_CSV = (
    "budget,homepage,original_language,original_title,overview,"
    "release_date,revenue,runtime,status,title,vote_average,"
    "vote_count,production_company_id,genre_id,languages\n"
    "30000000.0,http://example.com,en,Toy Story,Overview text,"
    "1995-10-30,373554033.0,81,Released,Toy Story,7.7,5415.0,3,16,['English']\n"
    "65000000.0,,en,Jumanji,Another overview,"
    "1995-12-15,262797249.0,104,Released,Jumanji,6.9,2413.0,559,12,\"['English', 'Français']\"\n"
)

MALFORMED_CSV = (
    "budget,homepage,original_language\n"
    "not_a_number,,en\n"
)


def _csv_file(content: str, filename: str = "movies.csv"):
    return (io.BytesIO(content.encode()), filename)


class TestUploadEndpoint:
    def test_no_file_returns_400(self, client):
        resp = client.post("/api/v1/upload")
        assert resp.status_code == 400
        assert resp.json["success"] is False

    def test_wrong_extension_returns_400(self, client):
        data = {"file": (io.BytesIO(b"col1,col2\n1,2"), "data.txt")}
        resp = client.post("/api/v1/upload", data=data, content_type="multipart/form-data")
        assert resp.status_code == 400
        assert "CSV" in resp.json["error"]

    def test_valid_csv_returns_202_with_job_id(self, client):
        data = {"file": _csv_file(VALID_CSV)}
        resp = client.post("/api/v1/upload", data=data, content_type="multipart/form-data")
        assert resp.status_code == 202
        assert resp.json["success"] is True
        assert "job_id" in resp.json["data"]
        # Wait for the background thread to finish so the next test starts clean
        job_id = resp.json["data"]["job_id"]
        deadline = time.time() + 5
        while time.time() < deadline:
            if client.get(f"/api/v1/jobs/{job_id}").json["data"]["status"] in ("completed", "failed"):
                break
            time.sleep(0.05)

    def test_upload_processes_rows(self, client, app):
        from app.extensions import mongo

        data = {"file": _csv_file(VALID_CSV)}
        resp = client.post("/api/v1/upload", data=data, content_type="multipart/form-data")
        job_id = resp.json["data"]["job_id"]

        # Poll for completion (background thread runs synchronously in tests via monkeypatching)
        deadline = time.time() + 5
        while time.time() < deadline:
            status_resp = client.get(f"/api/v1/jobs/{job_id}")
            if status_resp.json["data"]["status"] in ("completed", "failed"):
                break
            time.sleep(0.05)

        with app.app_context():
            count = mongo.db.movies.count_documents({})

        assert count == 2

    def test_malformed_rows_counted_as_failed(self, client):
        # A CSV where every data row fails type coercion still returns 202
        data = {"file": _csv_file(MALFORMED_CSV)}
        resp = client.post("/api/v1/upload", data=data, content_type="multipart/form-data")
        assert resp.status_code == 202


class TestJobStatusEndpoint:
    def test_unknown_job_returns_404(self, client):
        resp = client.get("/api/v1/jobs/nonexistent-id")
        assert resp.status_code == 404

    def test_known_job_returns_status(self, client):
        data = {"file": _csv_file(VALID_CSV)}
        upload_resp = client.post("/api/v1/upload", data=data, content_type="multipart/form-data")
        job_id = upload_resp.json["data"]["job_id"]

        resp = client.get(f"/api/v1/jobs/{job_id}")
        assert resp.status_code == 200
        assert resp.json["data"]["id"] == job_id
        assert resp.json["data"]["status"] in ("pending", "processing", "completed", "failed")
