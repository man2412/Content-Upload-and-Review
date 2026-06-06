"""
Shared pytest fixtures.
PyMongo is patched with an in-process dict-backed fake so no live MongoDB
instance is required to run the test suite.
"""
import pytest

from app import create_app
from tests.fakes import FakeMongoClient


@pytest.fixture(scope="session")
def app():
    test_app = create_app("testing")

    # Replace the real MongoClient with our in-memory fake
    from app import extensions
    extensions.mongo.cx = FakeMongoClient()
    extensions.mongo.db = extensions.mongo.cx.get_database("imdb_content_test")

    return test_app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture(autouse=True)
def clean_movies(app):
    from app.extensions import mongo
    with app.app_context():
        mongo.db.movies.drop()
    yield
    with app.app_context():
        mongo.db.movies.drop()
