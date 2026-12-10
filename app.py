import os
from flask import Flask, jsonify, request, send_from_directory
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.exceptions import RequestEntityTooLarge

from backend.auth import validate_csrf
from backend.database import check_db_health, init_db
from config import Config
from routes import ALL_BLUEPRINTS


limiter = Limiter(key_func=get_remote_address, default_limits=["200 per minute"])


def create_app(config_class=Config) -> Flask:
    base_dir = os.path.abspath(os.path.dirname(__file__))
    frontend_dir = os.path.join(base_dir, "frontend")

    app = Flask(__name__, static_folder=None)
    app.config.from_object(config_class)

    # Ensure upload directories exist
    for folder_key in (
        "DOCS_UPLOAD_FOLDER",
        "VIDEOS_UPLOAD_FOLDER",
        "THUMBNAILS_UPLOAD_FOLDER",
        "AVATARS_UPLOAD_FOLDER",
    ):
        os.makedirs(app.config[folder_key], exist_ok=True)

    init_db(app)
    limiter.init_app(app)

    for bp in ALL_BLUEPRINTS:
        app.register_blueprint(bp)

    # Rate limit sensitive auth and AI endpoints
    if app.config.get("RATELIMIT_ENABLED", True):
        limiter.limit("15 per minute")(app.view_functions["auth.login"])
        limiter.limit("10 per minute")(app.view_functions["auth.register"])
        limiter.limit("10 per minute")(app.view_functions["auth.forgot_password"])
        limiter.limit("25 per minute")(app.view_functions["study.ask_chatbot"])

    csrf_exempt_paths = {
        "/api/auth/login",
        "/api/auth/register",
        "/api/auth/forgot-password",
        "/api/auth/reset-password",
    }

    @app.before_request
    def csrf_guard():
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.path.startswith("/api/"):
            if request.path in csrf_exempt_paths:
                return None
            if not validate_csrf():
                return jsonify({"error": "Invalid or missing CSRF token. Refresh the page and try again."}), 403
        return None

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_err):
        return jsonify({"error": "Uploaded file exceeds the maximum allowed size."}), 413

    @app.errorhandler(404)
    def handle_404(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "API endpoint not found."}), 404
        return send_from_directory(frontend_dir, "index.html"), 404

    @app.errorhandler(500)
    def handle_500(err):
        app.logger.error("Internal server error: %s", err)
        return jsonify({"error": "An unexpected server error occurred. Please try again."}), 500

    @app.route("/api/health", methods=["GET"])
    def health():
        ok, db_msg = check_db_health()
        return jsonify({
            "status": "ok" if ok else "degraded",
            "database": db_msg,
        }), 200 if ok else 503

    # --- Frontend Static Routes ---
    @app.route("/favicon.ico")
    def favicon():
        return ("", 204)

    @app.route("/")
    def serve_index():
        return send_from_directory(frontend_dir, "index.html")

    @app.route("/<path:filename>")
    def serve_frontend(filename: str):
        safe_pages = {
            "index.html",
            "login.html",
            "register.html",
            "dashboard.html",
            "upload.html",
            "notes.html",
            "flashcards.html",
            "quiz.html",
            "chatbot.html",
            "planner.html",
            "progress.html",
            "reels.html",
            "profile.html",
            "creator.html",
            "friends.html",
        }
        if filename in safe_pages:
            return send_from_directory(frontend_dir, filename)
        if filename.startswith(("css/", "js/", "assets/")):
            target = os.path.join(frontend_dir, filename)
            if os.path.isfile(target):
                return send_from_directory(frontend_dir, filename)
        return jsonify({"error": "Page not found."}), 404

    @app.route("/uploads/<folder>/<path:filename>")
    def serve_public_uploads(folder: str, filename: str):
        # Documents remain strictly private and are never exposed via public URL
        folder_map = {
            "videos": app.config["VIDEOS_UPLOAD_FOLDER"],
            "thumbnails": app.config["THUMBNAILS_UPLOAD_FOLDER"],
            "avatars": app.config["AVATARS_UPLOAD_FOLDER"],
        }
        directory = folder_map.get(folder)
        if not directory:
            return jsonify({"error": "Access denied."}), 403
        return send_from_directory(directory, filename)

    return app


app = create_app()


if __name__ == "__main__":
    application = create_app()
    application.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
    )
