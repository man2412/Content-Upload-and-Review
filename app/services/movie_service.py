from datetime import datetime

from app.extensions import mongo

_SORT_MAP = {
    "release_date_asc": [("release_date", 1)],
    "release_date_desc": [("release_date", -1)],
    "rating_asc": [("vote_average", 1)],
    "rating_desc": [("vote_average", -1)],
}

VALID_SORT_OPTIONS = list(_SORT_MAP.keys())


def get_movies(
    page: int,
    per_page: int,
    year: int | None = None,
    language: str | None = None,
    sort_by: str = "release_date_desc",
) -> dict:
    query: dict = {}

    if year is not None:
        query["release_year"] = year

    if language:
        # Case-insensitive substring match against any element of the languages array
        query["languages"] = {"$elemMatch": {"$regex": language, "$options": "i"}}

    sort = _SORT_MAP[sort_by]
    skip = (page - 1) * per_page

    collection = mongo.db.movies
    total = collection.count_documents(query)
    cursor = collection.find(query, {"_id": 0}).sort(sort).skip(skip).limit(per_page)
    movies = [_serialize(doc) for doc in cursor]

    return {
        "movies": movies,
        "meta": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "total_pages": max(1, -(-total // per_page)),  # ceiling division
        },
    }


def _serialize(doc: dict) -> dict:
    if isinstance(doc.get("release_date"), datetime):
        doc["release_date"] = doc["release_date"].strftime("%Y-%m-%d")
    return doc
