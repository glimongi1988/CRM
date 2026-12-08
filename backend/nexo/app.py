import os
from pathlib import Path
from datetime import timedelta

from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from .errors import ApiError


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def create_app():
    load_dotenv(PROJECT_ROOT / ".env")
    database_url = os.environ.get("DATABASE_URL", "").strip()
    secret_key = os.environ.get("APP_SECRET_KEY", "").strip()
    if not database_url:
        raise RuntimeError("DATABASE_URL is required.")
    if len(secret_key) < 32:
        raise RuntimeError("APP_SECRET_KEY must contain at least 32 characters.")

    app = Flask(
        __name__,
        static_folder=str(PROJECT_ROOT / "web"),
        static_url_path="/assets",
    )
    app.config.update(
        DATABASE_URL=database_url,
        SECRET_KEY=secret_key,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
    )

    from .modules.auth.routes import auth_bp
    from .modules.companies.routes import companies_bp
    from .modules.identity.routes import identity_bp
    from .modules.providers.routes import providers_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(companies_bp)
    app.register_blueprint(identity_bp)
    app.register_blueprint(providers_bp)

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.errorhandler(ApiError)
    def handle_api_error(error):
        return jsonify({"error": {"code": error.code, "message": error.message}}), error.status

    @app.errorhandler(413)
    def handle_request_too_large(_error):
        return jsonify({"error": {"code": "request_too_large", "message": "El archivo o solicitud supera el tamaño permitido."}}), 413

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        if request.path.startswith("/api/"):
            return jsonify({"error": {"code": error.name.lower().replace(" ", "_"), "message": error.description}}), error.code
        return error

    return app
