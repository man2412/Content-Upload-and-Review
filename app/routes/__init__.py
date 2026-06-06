from app.routes.upload import upload_bp
from app.routes.movies import movies_bp


def register_routes(app):
    app.register_blueprint(upload_bp, url_prefix="/api/v1")
    app.register_blueprint(movies_bp, url_prefix="/api/v1")
