import os
from datetime import timedelta
from urllib.parse import quote_plus
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def build_database_uri() -> str:
    """Resolve the hosted database URL, normalizing provider URLs for SQLAlchemy."""
    explicit_url = (
        os.getenv("DATABASE_URL_POOLED", "").strip()
        or os.getenv("DATABASE_URL", "").strip()
    )
    if explicit_url:
        # SQLAlchemy needs an explicit DBAPI for PostgreSQL URLs.
        if explicit_url.startswith("postgres://"):
            return "postgresql+psycopg://" + explicit_url[len("postgres://"):]
        if explicit_url.startswith("postgresql://"):
            return "postgresql+psycopg://" + explicit_url[len("postgresql://"):]
        return explicit_url

    # Vercel functions cannot reach a MySQL server on the developer's machine.
    # Fail with an actionable message until a hosted DATABASE_URL is configured.
    if os.getenv("VERCEL"):
        raise RuntimeError("DATABASE_URL is required on Vercel. Connect a hosted PostgreSQL or MySQL database.")

    host = os.getenv("MYSQL_HOST", "localhost")
    port = os.getenv("MYSQL_PORT", "3306")
    user = os.getenv("MYSQL_USER", "root")
    password = quote_plus(os.getenv("MYSQL_PASSWORD", ""))
    database = os.getenv("MYSQL_DATABASE", "smartstudy_ai")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}?charset=utf8mb4"


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", os.urandom(32).hex())
    FLASK_ENV = os.getenv("FLASK_ENV", "production")

    SQLALCHEMY_DATABASE_URI = build_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }
    if os.getenv("VERCEL"):
        # Keep each serverless function instance from opening a large local pool.
        SQLALCHEMY_ENGINE_OPTIONS.update({"pool_size": 1, "max_overflow": 0})

    # Session security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "False").lower() == "true"
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)

    # AI Configuration
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    # Optional YouTube Data API key for subject-based automatic SmartReels discovery.
    YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "").strip()

    # SMTP is used to deliver password-reset tokens in production.
    MAIL_SERVER = os.getenv("MAIL_SERVER", "").strip()
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "").strip()
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_FROM = os.getenv("MAIL_FROM", MAIL_USERNAME).strip()
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USE_SSL = os.getenv("MAIL_USE_SSL", "false").lower() == "true"

    # Upload Paths & Limits
    upload_root_override = os.getenv("UPLOAD_ROOT", "").strip()
    if upload_root_override:
        UPLOAD_ROOT = (
            upload_root_override
            if os.path.isabs(upload_root_override)
            else os.path.join(BASE_DIR, upload_root_override)
        )
    elif os.getenv("VERCEL"):
        # Vercel's deployment bundle is read-only; only /tmp is writable there.
        UPLOAD_ROOT = "/tmp/smartstudy_ai_uploads"
    else:
        UPLOAD_ROOT = os.path.join(BASE_DIR, "uploads")
    DOCS_UPLOAD_FOLDER = os.path.join(UPLOAD_ROOT, "documents")
    VIDEOS_UPLOAD_FOLDER = os.path.join(UPLOAD_ROOT, "videos")
    THUMBNAILS_UPLOAD_FOLDER = os.path.join(UPLOAD_ROOT, "thumbnails")
    AVATARS_UPLOAD_FOLDER = os.path.join(UPLOAD_ROOT, "avatars")

    MAX_DOC_SIZE_BYTES = int(os.getenv("MAX_DOC_SIZE_MB", "20")) * 1024 * 1024
    MAX_VIDEO_SIZE_BYTES = int(os.getenv("MAX_VIDEO_SIZE_MB", "100")) * 1024 * 1024
    MAX_CONTENT_LENGTH = max(MAX_DOC_SIZE_BYTES, MAX_VIDEO_SIZE_BYTES) + (2 * 1024 * 1024)

    ALLOWED_DOC_EXTENSIONS = {"pdf", "ppt", "pptx", "doc", "docx"}
    ALLOWED_VIDEO_EXTENSIONS = {"mp4", "webm", "mov"}
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Rate limiting
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL", "sqlite:///:memory:")
    SQLALCHEMY_ENGINE_OPTIONS = {}
    RATELIMIT_ENABLED = False
