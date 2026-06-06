import logging

from flask import Flask
from app.config import config_by_name
from app.extensions import mongo
from app.routes import register_routes

logger = logging.getLogger(__name__)


def create_app(config_name="development"):
    app = Flask(__name__)
    app.config.from_object(config_by_name.get(config_name, config_by_name["default"]))

    mongo.init_app(app)

    if not app.config.get("SKIP_INDEXES"):
        with app.app_context():
            _create_indexes()

    register_routes(app)
    return app


def _create_indexes():
    try:
        db = mongo.db
        db.movies.create_index("release_date")
        db.movies.create_index("vote_average")
        db.movies.create_index("release_year")
        db.movies.create_index("languages")
        db.movies.create_index([("release_year", 1), ("languages", 1), ("release_date", -1)])
        logger.info("MongoDB indexes created.")
    except Exception as exc:
        # MongoDB may not be reachable yet; indexes will be created on reconnect.
        logger.warning("Could not create indexes at startup: %s", exc)
