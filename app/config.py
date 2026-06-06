import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/imdb_content")
    # 1.5 GB limit to accommodate up to 1 GB CSV files with headroom
    MAX_CONTENT_LENGTH = int(1.5 * 1024 * 1024 * 1024)
    BATCH_SIZE = 1000


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    MONGO_URI = os.getenv("TEST_MONGO_URI", "mongodb://localhost:27017/imdb_content_test")
    SKIP_INDEXES = True


class ProductionConfig(Config):
    DEBUG = False


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
