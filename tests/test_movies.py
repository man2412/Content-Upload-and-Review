"""Integration tests for the movies listing endpoint."""
from datetime import datetime

import pytest

from app.extensions import mongo


def _seed_movies(app, movies: list[dict]):
    with app.app_context():
        mongo.db.movies.insert_many(movies)


MOVIES = [
    {
        "title": "Toy Story",
        "original_title": "Toy Story",
        "release_date": datetime(1995, 10, 30),
        "release_year": 1995,
        "vote_average": 7.7,
        "vote_count": 5415,
        "languages": ["English"],
        "original_language": "en",
        "status": "Released",
    },
    {
        "title": "Jumanji",
        "original_title": "Jumanji",
        "release_date": datetime(1995, 12, 15),
        "release_year": 1995,
        "vote_average": 6.9,
        "vote_count": 2413,
        "languages": ["English", "Français"],
        "original_language": "en",
        "status": "Released",
    },
    {
        "title": "Heat",
        "original_title": "Heat",
        "release_date": datetime(1995, 12, 15),
        "release_year": 1995,
        "vote_average": 7.7,
        "vote_count": 1886,
        "languages": ["English", "Español"],
        "original_language": "en",
        "status": "Released",
    },
    {
        "title": "Inception",
        "original_title": "Inception",
        "release_date": datetime(2010, 7, 16),
        "release_year": 2010,
        "vote_average": 8.3,
        "vote_count": 22000,
        "languages": ["English", "日本語"],
        "original_language": "en",
        "status": "Released",
    },
]


class TestListMovies:
    def setup_method(self):
        pass

    def test_empty_db_returns_empty_list(self, client):
        resp = client.get("/api/v1/movies")
        assert resp.status_code == 200
        assert resp.json["data"] == []
        assert resp.json["meta"]["total"] == 0

    def test_returns_all_movies(self, client, app):
        _seed_movies(app, MOVIES)
        resp = client.get("/api/v1/movies")
        assert resp.status_code == 200
        assert resp.json["meta"]["total"] == 4

    def test_pagination_page_and_per_page(self, client, app):
        _seed_movies(app, MOVIES)
        resp = client.get("/api/v1/movies?page=1&per_page=2")
        assert resp.status_code == 200
        data = resp.json
        assert len(data["data"]) == 2
        assert data["meta"]["page"] == 1
        assert data["meta"]["per_page"] == 2
        assert data["meta"]["total"] == 4
        assert data["meta"]["total_pages"] == 2

    def test_pagination_second_page(self, client, app):
        _seed_movies(app, MOVIES)
        resp = client.get("/api/v1/movies?page=2&per_page=2")
        assert resp.status_code == 200
        assert len(resp.json["data"]) == 2

    def test_per_page_capped_at_100(self, client, app):
        _seed_movies(app, MOVIES)
        resp = client.get("/api/v1/movies?per_page=500")
        assert resp.status_code == 200
        assert resp.json["meta"]["per_page"] == 100

    def test_filter_by_year(self, client, app):
        _seed_movies(app, MOVIES)
        resp = client.get("/api/v1/movies?year=2010")
        assert resp.status_code == 200
        data = resp.json["data"]
        assert len(data) == 1
        assert data[0]["title"] == "Inception"

    def test_filter_by_language_exact(self, client, app):
        _seed_movies(app, MOVIES)
        resp = client.get("/api/v1/movies?language=Español")
        assert resp.status_code == 200
        titles = [m["title"] for m in resp.json["data"]]
        assert "Heat" in titles
        assert "Toy Story" not in titles

    def test_filter_by_language_case_insensitive(self, client, app):
        _seed_movies(app, MOVIES)
        resp = client.get("/api/v1/movies?language=english")
        assert resp.status_code == 200
        assert resp.json["meta"]["total"] == 4  # all have English

    def test_filter_year_and_language_combined(self, client, app):
        _seed_movies(app, MOVIES)
        resp = client.get("/api/v1/movies?year=1995&language=Español")
        assert resp.status_code == 200
        data = resp.json["data"]
        assert len(data) == 1
        assert data[0]["title"] == "Heat"

    def test_sort_release_date_asc(self, client, app):
        _seed_movies(app, MOVIES)
        resp = client.get("/api/v1/movies?sort_by=release_date_asc")
        dates = [m["release_date"] for m in resp.json["data"]]
        assert dates == sorted(dates)

    def test_sort_release_date_desc(self, client, app):
        _seed_movies(app, MOVIES)
        resp = client.get("/api/v1/movies?sort_by=release_date_desc")
        dates = [m["release_date"] for m in resp.json["data"]]
        assert dates == sorted(dates, reverse=True)

    def test_sort_rating_asc(self, client, app):
        _seed_movies(app, MOVIES)
        resp = client.get("/api/v1/movies?sort_by=rating_asc")
        ratings = [m["vote_average"] for m in resp.json["data"]]
        assert ratings == sorted(ratings)

    def test_sort_rating_desc(self, client, app):
        _seed_movies(app, MOVIES)
        resp = client.get("/api/v1/movies?sort_by=rating_desc")
        ratings = [m["vote_average"] for m in resp.json["data"]]
        assert ratings == sorted(ratings, reverse=True)

    def test_invalid_sort_by_returns_400(self, client):
        resp = client.get("/api/v1/movies?sort_by=invalid_field")
        assert resp.status_code == 400
        assert resp.json["success"] is False

    def test_invalid_page_returns_400(self, client):
        resp = client.get("/api/v1/movies?page=abc")
        assert resp.status_code == 400

    def test_invalid_year_returns_400(self, client):
        resp = client.get("/api/v1/movies?year=notayear")
        assert resp.status_code == 400

    def test_release_date_serialized_as_string(self, client, app):
        _seed_movies(app, [MOVIES[0]])
        resp = client.get("/api/v1/movies")
        movie = resp.json["data"][0]
        assert isinstance(movie["release_date"], str)
        assert movie["release_date"] == "1995-10-30"

    def test_no_id_field_in_response(self, client, app):
        _seed_movies(app, [MOVIES[0]])
        resp = client.get("/api/v1/movies")
        movie = resp.json["data"][0]
        assert "_id" not in movie
