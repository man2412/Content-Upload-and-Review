# IMDb Content Upload and Review System

A Flask + MongoDB REST API that lets the IMDb content team upload movie data via CSV and query it with pagination, filtering, and sorting.

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Prerequisites](#prerequisites)
3. [Setup & Run](#setup--run)
4. [API Reference](#api-reference)
5. [Running Tests](#running-tests)
6. [Postman Collection](#postman-collection)
7. [Design Decisions](#design-decisions)

---

## Architecture Overview

```
app/
├── routes/
│   ├── upload.py   # POST /api/v1/upload, GET /api/v1/jobs/<id>
│   └── movies.py   # GET /api/v1/movies
├── services/
│   ├── csv_processor.py  # streaming CSV parse + batch MongoDB inserts
│   ├── movie_service.py  # query logic (filter, sort, paginate)
│   └── job_store.py      # in-memory job tracking for background uploads
├── utils/
│   └── response.py       # consistent JSON response helpers
├── config.py
└── extensions.py         # Flask-PyMongo instance
```

**Large file support:** Uploaded files are spooled to a temp file (Werkzeug default) and processed in a **background daemon thread**, so the HTTP response is immediate (202). The file is read line-by-line and written to MongoDB in batches of 1 000 rows — memory usage stays constant regardless of file size.

---

## Prerequisites

| Tool        | Version |
|-------------|---------|
| Python      | 3.11+   |
| MongoDB     | 6.0+    |
| pip         | latest  |

---

## Setup & Run

```bash
# 1. Clone / enter the project
cd Content-Upload-and-Review

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env if your MongoDB URI differs from the default (mongodb://localhost:27017/imdb_content)

# 5. Start MongoDB (if not already running)
# macOS with Homebrew:
brew services start mongodb-community
# or directly:
mongod --dbpath /usr/local/var/mongodb

# 6. Run the development server
flask run
# or
python run.py
```

The server starts on **http://localhost:5000**.

### Production

```bash
gunicorn "app:create_app('production')" --workers 4 --bind 0.0.0.0:8000
```

---

## API Reference

### Base URL

```
http://localhost:5000/api/v1
```

### Response envelope

All responses share a consistent structure:

```json
{
  "success": true,
  "message": "OK",
  "data": { ... },
  "meta": { ... }
}
```

Errors return `success: false` and an `error` string.

---

### 1. Upload CSV

```
POST /api/v1/upload
Content-Type: multipart/form-data
```

| Field | Type | Description |
|-------|------|-------------|
| `file` | file | CSV file (up to 1 GB) |

**Expected CSV columns:**

`budget, homepage, original_language, original_title, overview, release_date, revenue, runtime, status, title, vote_average, vote_count, production_company_id, genre_id, languages`

`release_date` format: `YYYY-MM-DD`  
`languages` format: Python list literal, e.g. `['English', 'Français']`

**Response 202**

```json
{
  "success": true,
  "message": "CSV upload received. Processing started in the background.",
  "data": { "job_id": "a1b2c3d4-e5f6-..." }
}
```

---

### 2. Get Job Status

```
GET /api/v1/jobs/{job_id}
```

**Response 200**

```json
{
  "success": true,
  "message": "OK",
  "data": {
    "id": "a1b2c3d4-e5f6-...",
    "status": "completed",
    "created_at": "2024-01-01T10:00:00+00:00",
    "started_at": "2024-01-01T10:00:01+00:00",
    "completed_at": "2024-01-01T10:02:35+00:00",
    "processed": 4803,
    "failed": 0,
    "error": null
  }
}
```

`status` values: `pending` → `processing` → `completed` / `failed`

---

### 3. List Movies

```
GET /api/v1/movies
```

| Parameter | Type   | Default             | Description |
|-----------|--------|---------------------|-------------|
| `page`    | int    | `1`                 | Page number (1-based) |
| `per_page`| int    | `20` (max `100`)    | Results per page |
| `year`    | int    | —                   | Filter by release year |
| `language`| string | —                   | Case-insensitive substring match on any language |
| `sort_by` | string | `release_date_desc` | `release_date_asc`, `release_date_desc`, `rating_asc`, `rating_desc` |

**Response 200**

```json
{
  "success": true,
  "message": "OK",
  "data": [
    {
      "title": "Toy Story",
      "original_title": "Toy Story",
      "release_date": "1995-10-30",
      "release_year": 1995,
      "vote_average": 7.7,
      "vote_count": 5415,
      "languages": ["English"],
      "original_language": "en",
      "overview": "Led by Woody...",
      "budget": 30000000.0,
      "revenue": 373554033.0,
      "runtime": 81,
      "status": "Released",
      "homepage": "http://toystory.disney.com/toy-story",
      "production_company_id": 3,
      "genre_id": 16
    }
  ],
  "meta": {
    "page": 1,
    "per_page": 20,
    "total": 4803,
    "total_pages": 241
  }
}
```

---

## Running Tests

Tests use **mongomock** — no live MongoDB instance required.

```bash
# Install dependencies (if not already done)
pip install -r requirements.txt

# Run all tests
pytest

# Verbose output
pytest -v

# Specific test file
pytest tests/test_movies.py -v
```

---

## Postman Collection

Import `postman/IMDb_Content_API.postman_collection.json` into Postman:

1. Open Postman → **Import** → select the file
2. Set the `base_url` collection variable to `http://localhost:5000` (already the default)
3. Run **Upload CSV File** first — the `job_id` is automatically stored in a collection variable
4. Run **Get Job Status** to poll until `status == "completed"`
5. Run any **Movies** request to query the imported data

Each request includes automated test scripts that validate status codes and response shape.

---

## Design Decisions

### Streaming CSV for 1 GB files
`csv.DictReader` wraps the file handle and yields one row at a time — memory usage is O(batch_size), not O(file_size). Batches of 1 000 documents are sent to MongoDB via `insert_many`, which minimises round-trips.

### Background processing with job tracking
Uploading a 1 GB file would exceed any reasonable HTTP timeout if done synchronously. The file is saved to a temp path by Werkzeug, then handed to a daemon thread. The API returns 202 immediately with a `job_id`. Clients poll `GET /jobs/{id}` until complete.

### MongoDB indexes
Four indexes are created on startup:

| Index | Purpose |
|-------|---------|
| `release_date` | Sort by date |
| `vote_average` | Sort by rating |
| `release_year` | Filter by year |
| `languages` | Multikey index for array language filter |

A compound index `(release_year, languages, release_date)` covers the most common filter + sort combination without a separate sort pass.

### Language filtering
Languages are stored as an array (e.g. `["English", "Français"]`). Filtering uses `$elemMatch` with a case-insensitive regex, so `?language=english` matches documents containing `"English"`.

### No duplicate detection
The current implementation inserts all rows from every uploaded CSV without deduplication. In production you would add a unique index on `(original_title, release_date)` and use `update_many` with `upsert=True` instead of `insert_many`.
