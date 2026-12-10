import os
import secrets
from datetime import datetime, timedelta, timezone
from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.utils import secure_filename

from backend.auth import (
    get_current_user,
    get_or_create_csrf_token,
    hash_password,
    login_required,
    login_user_session,
    logout_user_session,
    validate_registration_payload,
    verify_password,
)
from backend.database import db
from backend.email_service import email_is_configured, send_password_reset_email
from models.reel_models import CreatorProfile
from models.user import User

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.route("/csrf-token", methods=["GET"])
def csrf_token():
    return jsonify({"csrf_token": get_or_create_csrf_token()})


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    errors = validate_registration_payload(data)
    if errors:
        return jsonify({"error": " ".join(errors), "errors": errors}), 400

    full_name = data["full_name"].strip()
    username = data["username"].strip()
    email = data["email"].strip().lower()
    password = data["password"]
    role = data.get("role", "student")
    if role not in ("student", "creator"):
        role = "student"

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 409
    if User.query.filter_by(username=username).first():
        return jsonify({"error": "This username is already taken."}), 409

    user = User(
        full_name=full_name,
        username=username,
        email=email,
        password_hash=hash_password(password),
        role=role,
        education_level=(data.get("education_level") or "Undergraduate").strip()[:80],
        preferred_language=(data.get("preferred_language") or "English").strip()[:40],
    )
    db.session.add(user)
    db.session.flush()

    if role == "creator":
        creator = CreatorProfile(
            user_id=user.id,
            display_name=full_name,
            headline="Educational Content Creator",
            bio="Sharing bite-sized educational lessons on SmartReels.",
        )
        db.session.add(creator)

    db.session.commit()
    token = login_user_session(user)
    return jsonify({
        "message": "Registration successful.",
        "user": user.to_dict(),
        "csrf_token": token,
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    identifier = (data.get("identifier") or data.get("email") or data.get("username") or "").strip()
    password = data.get("password") or ""

    if not identifier or not password:
        return jsonify({"error": "Email/username and password are required."}), 400

    user = User.query.filter(
        (User.email == identifier.lower()) | (User.username == identifier)
    ).first()

    if not user or not verify_password(user.password_hash, password):
        return jsonify({"error": "Invalid credentials. Please check your email/username and password."}), 401

    token = login_user_session(user)
    return jsonify({
        "message": "Login successful.",
        "user": user.to_dict(),
        "csrf_token": token,
    })


@auth_bp.route("/logout", methods=["POST"])
def logout():
    logout_user_session()
    return jsonify({"message": "Logged out successfully."})


@auth_bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    if not email:
        return jsonify({"error": "Email address is required."}), 400

    is_development = current_app.config.get("FLASK_ENV") == "development" or current_app.config.get("TESTING")
    if not is_development and not email_is_configured(current_app.config):
        current_app.logger.error("Password reset email is unavailable: SMTP is not configured.")
        return jsonify({"error": "Password reset email is not configured. The app owner must add SMTP settings in the deployment environment."}), 503

    user = User.query.filter_by(email=email).first()
    response = {
        "message": "If an account exists for that email, a password reset token has been generated."
    }
    if user:
        raw_token = secrets.token_urlsafe(24)
        user.reset_token = hash_password(raw_token)
        user.reset_token_expires_at = (
            datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=30)
        )
        db.session.commit()
        if is_development:
            response["dev_reset_token"] = raw_token
            response["note"] = "Development mode: use this token in the Reset Password form (expires in 30 minutes)."
        else:
            try:
                send_password_reset_email(current_app.config, user.email, raw_token)
                response["message"] = "If an account exists for that email, a password reset token has been sent."
            except Exception:
                current_app.logger.exception("Could not send a password reset email.")
                user.reset_token = None
                user.reset_token_expires_at = None
                db.session.commit()
                return jsonify({"error": "Could not send the reset email. Please try again later."}), 503

    return jsonify(response)


@auth_bp.route("/reset-password", methods=["POST"])
def reset_password():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    token = (data.get("token") or "").strip()
    new_password = data.get("new_password") or ""

    if not email or not token or len(new_password) < 8:
        return jsonify({"error": "Email, valid reset token, and a new password (8+ chars) are required."}), 400

    user = User.query.filter_by(email=email).first()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if (
        not user
        or not user.reset_token
        or not user.reset_token_expires_at
        or user.reset_token_expires_at < now
        or not verify_password(user.reset_token, token)
    ):
        return jsonify({"error": "Invalid or expired password reset token."}), 400

    user.password_hash = hash_password(new_password)
    user.reset_token = None
    user.reset_token_expires_at = None
    db.session.commit()
    return jsonify({"message": "Password updated successfully. You can now log in."})


@auth_bp.route("/me", methods=["GET"])
def me():
    user = get_current_user()
    if not user:
        return jsonify({"authenticated": False, "user": None, "csrf_token": get_or_create_csrf_token()})
    return jsonify({
        "authenticated": True,
        "user": user.to_dict(),
        "csrf_token": get_or_create_csrf_token(),
    })


@auth_bp.route("/profile", methods=["PUT"])
@login_required
def update_profile():
    data = request.get_json(silent=True) or {}
    user = g.user

    if "full_name" in data and data["full_name"].strip():
        user.full_name = data["full_name"].strip()[:120]
    if "bio" in data:
        user.bio = (data["bio"] or "").strip()[:1000]
    if "education_level" in data:
        user.education_level = (data["education_level"] or "").strip()[:80]
    if "preferred_language" in data:
        allowed_langs = {"English", "Simple English", "Hindi", "Hinglish", "Marathi"}
        lang = (data["preferred_language"] or "English").strip()
        if lang in allowed_langs:
            user.preferred_language = lang
    if "daily_learning_goal_mins" in data:
        try:
            mins = int(data["daily_learning_goal_mins"])
            user.daily_learning_goal_mins = max(5, min(480, mins))
        except (TypeError, ValueError):
            return jsonify({"error": "Daily learning goal must be a valid number of minutes."}), 400

    if data.get("become_creator") and not user.creator_profile:
        creator = CreatorProfile(
            user_id=user.id,
            display_name=user.full_name,
            headline=(data.get("creator_headline") or "Educational Creator").strip()[:200],
            bio=user.bio or "Educator on SmartReels",
        )
        if user.role == "student":
            user.role = "creator"
        db.session.add(creator)

    db.session.commit()
    return jsonify({"message": "Profile updated successfully.", "user": user.to_dict()})


@auth_bp.route("/change-password", methods=["POST"])
@login_required
def change_password():
    data = request.get_json(silent=True) or {}
    current_pw = data.get("current_password") or ""
    new_pw = data.get("new_password") or ""

    if not verify_password(g.user.password_hash, current_pw):
        return jsonify({"error": "Current password is incorrect."}), 400
    if len(new_pw) < 8:
        return jsonify({"error": "New password must be at least 8 characters."}), 400

    g.user.password_hash = hash_password(new_pw)
    db.session.commit()
    return jsonify({"message": "Password changed successfully."})


@auth_bp.route("/avatar", methods=["POST"])
@login_required
def upload_avatar():
    if "avatar" not in request.files:
        return jsonify({"error": "No image file provided."}), 400
    file = request.files["avatar"]
    if not file.filename:
        return jsonify({"error": "No selected file."}), 400

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in current_app.config["ALLOWED_IMAGE_EXTENSIONS"]:
        return jsonify({"error": "Allowed avatar formats: png, jpg, jpeg, webp."}), 400

    os.makedirs(current_app.config["AVATARS_UPLOAD_FOLDER"], exist_ok=True)
    filename = secure_filename(f"user_{g.user.id}_{secrets.token_hex(6)}.{ext}")
    save_path = os.path.join(current_app.config["AVATARS_UPLOAD_FOLDER"], filename)
    file.save(save_path)
    g.user.avatar_url = f"/uploads/avatars/{filename}"
    db.session.commit()
    return jsonify({"message": "Avatar updated.", "avatar_url": g.user.avatar_url, "user": g.user.to_dict()})
