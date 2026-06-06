from flask import Blueprint, request

from app.services.movie_service import VALID_SORT_OPTIONS, get_movies
from app.utils.response import error_response, success_response

movies_bp = Blueprint("movies", __name__)

_MAX_PER_PAGE = 100
_DEFAULT_PER_PAGE = 20


@movies_bp.route("/movies", methods=["GET"])
def list_movies():
    """
    List movies with pagination, filtering, and sorting.

    Query parameters:
      page         (int, default 1)
      per_page     (int, default 20, max 100)
      year         (int) — filter by release year
      language     (str) — case-insensitive substring filter on languages
      sort_by      (str) — one of: release_date_asc, release_date_desc,
                           rating_asc, rating_desc  (default: release_date_desc)
    """
    try:
        page = int(request.args.get("page", 1))
        if page < 1:
            raise ValueError
    except (ValueError, TypeError):
        return error_response("'page' must be a positive integer.", 400)

    try:
        per_page = int(request.args.get("per_page", _DEFAULT_PER_PAGE))
        if per_page < 1:
            raise ValueError
    except (ValueError, TypeError):
        return error_response("'per_page' must be a positive integer.", 400)
    per_page = min(per_page, _MAX_PER_PAGE)

    year_raw = request.args.get("year")
    year = None
    if year_raw is not None:
        try:
            year = int(year_raw)
        except ValueError:
            return error_response("'year' must be an integer.", 400)

    language = request.args.get("language") or None

    sort_by = request.args.get("sort_by", "release_date_desc")
    if sort_by not in VALID_SORT_OPTIONS:
        return error_response(
            f"'sort_by' must be one of: {', '.join(VALID_SORT_OPTIONS)}.", 400
        )

    result = get_movies(
        page=page,
        per_page=per_page,
        year=year,
        language=language,
        sort_by=sort_by,
    )

    return success_response(data=result["movies"], meta=result["meta"])
