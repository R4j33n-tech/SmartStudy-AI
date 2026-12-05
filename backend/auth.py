import functools
import re
import secrets
from flask import g, jsonify, request, session, current_app
from werkzeug.security import check_password_hash, generate_password_hash
from backend.database import db
from models.user import User


EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_REGEX = re.compile(r"^[a-zA-Z0-9_.-]{3,40}$")


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="pbkdf2:sha256", salt_length=16)


def verify_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def get_or_create_csrf_token() -> str:
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def validate_csrf() -> bool:
    """Validate X-CSRF-Token header against session token when CSRF is enabled."""
    if current_app.config.get("TESTING") and not current_app.config.get("WTF_CSRF_ENABLED", False):
        return True
    expected = session.get("csrf_token")
    provided = request.headers.get("X-CSRF-Token") or (request.form.get("csrf_token") if request.form else None)
    if not expected or not provided:
        return False
    return secrets.compare_digest(expected, provided)


def get_current_user() -> User | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    if hasattr(g, "_current_user"):
        return g._current_user
    user = db.session.get(User, user_id)
    g._current_user = user
    return user


def login_user_session(user: User) -> str:
    session.clear()
    session.permanent = True
    session["user_id"] = user.id
    session["role"] = user.role
    token = get_or_create_csrf_token()
    return token


def logout_user_session() -> None:
    session.clear()


def login_required(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return jsonify({"error": "Authentication required. Please log in."}), 401
        g.user = user
        return fn(*args, **kwargs)
    return wrapper


def creator_required(fn):
    @functools.wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if g.user.role not in ("creator", "admin") and not g.user.creator_profile:
            return jsonify({"error": "Creator or administrator access required."}), 403
        return fn(*args, **kwargs)
    return wrapper


def validate_registration_payload(data: dict) -> list[str]:
    errors = []
    full_name = (data.get("full_name") or "").strip()
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if len(full_name) < 2 or len(full_name) > 120:
        errors.append("Full name must be between 2 and 120 characters.")
    if not USERNAME_REGEX.match(username):
        errors.append("Username must be 3-40 characters (letters, numbers, _, ., -).")
    if not EMAIL_REGEX.match(email):
        errors.append("Please provide a valid email address.")
    if len(password) < 8:
        errors.append("Password must be at least 8 characters long.")
    return errors
