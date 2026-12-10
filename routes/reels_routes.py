import json
from datetime import date
from flask import Blueprint, g, jsonify, request
from backend.ai_service import AIServiceError, explain_in_language
from backend.auth import creator_required, login_required
from backend.database import db
from backend.notes_service import create_ai_flashcards, create_ai_note
from backend.quiz_service import create_ai_quiz
from backend.recommendation_service import (
    get_personalized_feed,
    get_recommended_topics,
    record_interest_signal,
    reset_recommendation_history,
)
from backend.youtube_reels_service import ensure_auto_youtube_reels
from backend.reels_service import (
    add_reel_comment,
    get_or_create_creator_profile,
    record_reel_watch,
    save_uploaded_reel,
    submit_reel_mini_quiz,
    toggle_follow_creator,
    toggle_reel_like,
    toggle_reel_save,
)
from models.reel_models import Reel, ReelCategory, ReelComment, UserInterest
from models.study_models import RevisionTopic

reels_bp = Blueprint("reels", __name__, url_prefix="/api")


@reels_bp.route("/reels/categories", methods=["GET"])
@login_required
def list_categories():
    cats = ReelCategory.query.order_by(ReelCategory.id.asc()).all()
    return jsonify({"categories": [c.to_dict() for c in cats]})


@reels_bp.route("/reels/feed", methods=["GET"])
@login_required
def reels_feed():
    feed_type = request.args.get("feed_type", "for_you")
    category_slug = (request.args.get("category") or "").strip()
    search_query = (request.args.get("q") or "").strip()
    limit = min(50, max(1, int(request.args.get("limit", 20))))

    result = get_personalized_feed(
        user_id=g.user.id,
        feed_type=feed_type,
        category_slug=category_slug,
        search_query=search_query,
        limit=limit,
    )
    if not result["reels"] and feed_type in ("for_you", "trending"):
        topics = [category_slug] if category_slug else ([search_query] if search_query else get_recommended_topics(g.user.id)[:2])
        if ensure_auto_youtube_reels(topics):
            result = get_personalized_feed(
                user_id=g.user.id,
                feed_type=feed_type,
                category_slug=category_slug,
                search_query=search_query,
                limit=limit,
            )
    return jsonify(result)


@reels_bp.route("/reels/<int:reel_id>/like", methods=["POST"])
@login_required
def like_reel(reel_id: int):
    try:
        return jsonify(toggle_reel_like(g.user.id, reel_id))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404


@reels_bp.route("/reels/<int:reel_id>/save", methods=["POST"])
@login_required
def save_reel(reel_id: int):
    try:
        return jsonify(toggle_reel_save(g.user.id, reel_id))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404


@reels_bp.route("/reels/<int:reel_id>/view", methods=["POST"])
@login_required
def view_reel(reel_id: int):
    data = request.get_json(silent=True) or {}
    try:
        res = record_reel_watch(
            user_id=g.user.id,
            reel_id=reel_id,
            watch_duration_seconds=int(data.get("watch_duration_seconds", 0)),
            completed=bool(data.get("completed", False)),
            not_interested=bool(data.get("not_interested", False)),
        )
        return jsonify(res)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404


@reels_bp.route("/reels/<int:reel_id>/report", methods=["POST"])
@login_required
def report_reel(reel_id: int):
    reel = db.session.get(Reel, reel_id)
    if not reel:
        return jsonify({"error": "Reel not found."}), 404
    reel.reports_count = (reel.reports_count or 0) + 1
    db.session.commit()
    return jsonify({"message": "Thank you. The educational content report has been recorded for review."})


@reels_bp.route("/reels/<int:reel_id>/comments", methods=["GET"])
@login_required
def get_comments(reel_id: int):
    comments = ReelComment.query.filter_by(reel_id=reel_id).order_by(ReelComment.created_at.desc()).all()
    return jsonify({"comments": [c.to_dict() for c in comments]})


@reels_bp.route("/reels/<int:reel_id>/comments", methods=["POST"])
@login_required
def post_comment(reel_id: int):
    data = request.get_json(silent=True) or {}
    try:
        comment = add_reel_comment(g.user.id, reel_id, data.get("comment_text", ""))
        return jsonify({"comment": comment.to_dict()}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@reels_bp.route("/reels/<int:reel_id>/quiz", methods=["POST"])
@login_required
def attempt_reel_quiz(reel_id: int):
    data = request.get_json(silent=True) or {}
    try:
        res = submit_reel_mini_quiz(g.user.id, reel_id, data.get("answers") or {})
        return jsonify(res)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@reels_bp.route("/reels/<int:reel_id>/learn-more", methods=["POST"])
@login_required
def reel_learn_more(reel_id: int):
    """Bridge a reel directly to AI Explanation, Notes, Flashcards, Quiz, or Revision."""
    reel = db.session.get(Reel, reel_id)
    if not reel:
        return jsonify({"error": "Reel not found."}), 404

    data = request.get_json(silent=True) or {}
    action = data.get("action", "explain")
    language = data.get("language") or g.user.preferred_language or "Simple English"
    cat_name = reel.category.name if reel.category else "Technology"
    context_blob = (
        f"Topic: {reel.title}\n"
        f"Subject: {cat_name}\n"
        f"Description: {reel.description or ''}\n"
        f"Captions/Transcript: {reel.captions_text or ''}"
    )

    try:
        if action == "explain":
            explanation = explain_in_language(concept=reel.title, language=language, context_text=context_blob)
            return jsonify({"action": "explain", "explanation": explanation})
        if action == "notes":
            note = create_ai_note(
                user_id=g.user.id,
                note_type="short",
                subject=cat_name,
                topic=reel.title,
                language=language,
                custom_text=context_blob,
                title=f"Reel Notes: {reel.title}",
            )
            return jsonify({"action": "notes", "note": note.to_dict()})
        if action == "flashcards":
            cards = create_ai_flashcards(
                user_id=g.user.id,
                subject=cat_name,
                topic=reel.title,
                count=5,
                language=language,
                custom_text=context_blob,
            )
            return jsonify({"action": "flashcards", "flashcards": [c.to_dict() for c in cards]})
        if action == "quiz":
            quiz = create_ai_quiz(
                user_id=g.user.id,
                title=f"Practice Quiz: {reel.title}",
                subject=cat_name,
                topic=reel.title,
                difficulty="Medium",
                count=4,
                language=language,
                custom_text=context_blob,
            )
            return jsonify({"action": "quiz", "quiz": quiz.to_dict(include_questions=True)})
        if action == "add_revision":
            rev = RevisionTopic(
                user_id=g.user.id,
                subject=cat_name[:120],
                topic=reel.title[:180],
                priority="medium",
                mastery_score=50.0,
                source="reel",
                status="pending",
                next_revision_date=date.today(),
                notes=f"Added from SmartReel: {reel.title}",
            )
            db.session.add(rev)
            db.session.commit()
            return jsonify({"action": "add_revision", "message": "Added topic to your Smart Revision & Planner queue.", "revision": rev.to_dict()})

        return jsonify({"error": "Unsupported Learn More action."}), 400
    except AIServiceError as exc:
        return jsonify({"error": str(exc)}), exc.status_code


@reels_bp.route("/creators/<int:creator_id>/follow", methods=["POST"])
@login_required
def follow_creator(creator_id: int):
    try:
        return jsonify(toggle_follow_creator(g.user.id, creator_id))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404


# --- USER INTERESTS MANAGEMENT ---
@reels_bp.route("/interests", methods=["GET"])
@login_required
def get_interests():
    interests = UserInterest.query.filter_by(user_id=g.user.id).order_by(UserInterest.interest_score.desc()).all()
    return jsonify({"interests": [i.to_dict() for i in interests]})


@reels_bp.route("/interests", methods=["POST"])
@login_required
def save_interests():
    data = request.get_json(silent=True) or {}
    category_ids = data.get("category_ids") or []
    keywords = data.get("keywords") or []

    for cid in category_ids:
        cat = db.session.get(ReelCategory, int(cid))
        if cat:
            record_interest_signal(g.user.id, cat.name, category_id=cat.id, delta=5.0, source="selected")
    for kw in keywords:
        if isinstance(kw, str) and kw.strip():
            record_interest_signal(g.user.id, kw.strip(), category_id=None, delta=4.0, source="selected")

    interests = UserInterest.query.filter_by(user_id=g.user.id).order_by(UserInterest.interest_score.desc()).all()
    return jsonify({"message": "Learning interests updated.", "interests": [i.to_dict() for i in interests]})


@reels_bp.route("/interests/reset", methods=["POST"])
@login_required
def reset_interests():
    reset_recommendation_history(g.user.id)
    return jsonify({"message": "Recommendation history has been reset."})


# --- CREATOR STUDIO & UPLOAD ---
@reels_bp.route("/creator/dashboard", methods=["GET"])
@creator_required
def creator_dashboard():
    creator = get_or_create_creator_profile(g.user)
    my_reels = Reel.query.filter_by(creator_id=creator.id).order_by(Reel.created_at.desc()).all()
    return jsonify({
        "creator": creator.to_dict(),
        "reels": [r.to_dict(current_user_id=g.user.id) for r in my_reels],
    })


@reels_bp.route("/reels/upload", methods=["POST"])
@creator_required
def upload_reel():
    title = (request.form.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Reel title is required."}), 400

    try:
        category_id = int(request.form.get("category_id") or 0)
    except ValueError:
        return jsonify({"error": "Valid educational category is required."}), 400

    quiz_questions = []
    raw_quiz = request.form.get("quiz_questions_json")
    if raw_quiz:
        try:
            quiz_questions = json.loads(raw_quiz)
        except json.JSONDecodeError:
            return jsonify({"error": "Invalid mini quiz JSON format."}), 400

    try:
        reel = save_uploaded_reel(
            user=g.user,
            video_file=request.files.get("video"),
            thumbnail_file=request.files.get("thumbnail"),
            title=title,
            category_id=category_id,
            description=request.form.get("description", ""),
            hashtags=request.form.get("hashtags", ""),
            captions_text=request.form.get("captions_text", ""),
            difficulty=request.form.get("difficulty", "Beginner"),
            language=request.form.get("language", "English"),
            duration_seconds=int(request.form.get("duration_seconds") or 60),
            is_published=request.form.get("is_published", "true").lower() == "true",
            quiz_questions=quiz_questions,
        )
        return jsonify({"message": "Educational reel uploaded successfully.", "reel": reel.to_dict(current_user_id=g.user.id)}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@reels_bp.route("/reels/<int:reel_id>/publish", methods=["PATCH"])
@creator_required
def toggle_publish_reel(reel_id: int):
    creator = get_or_create_creator_profile(g.user)
    reel = Reel.query.filter_by(id=reel_id).first()
    if not reel:
        return jsonify({"error": "Reel not found."}), 404
    if reel.creator_id != creator.id and g.user.role != "admin":
        return jsonify({"error": "Unauthorized to modify this reel."}), 403
    data = request.get_json(silent=True) or {}
    reel.is_published = bool(data.get("is_published", not reel.is_published))
    db.session.commit()
    return jsonify({"message": "Publish status updated.", "is_published": reel.is_published})


@reels_bp.route("/reels/<int:reel_id>", methods=["DELETE"])
@creator_required
def delete_reel(reel_id: int):
    creator = get_or_create_creator_profile(g.user)
    reel = Reel.query.filter_by(id=reel_id).first()
    if not reel:
        return jsonify({"error": "Reel not found."}), 404
    if reel.creator_id != creator.id and g.user.role != "admin":
        return jsonify({"error": "Unauthorized to delete this reel."}), 403
    db.session.delete(reel)
    db.session.commit()
    return jsonify({"message": "Reel deleted successfully."})
