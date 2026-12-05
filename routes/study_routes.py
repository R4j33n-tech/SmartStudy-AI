from flask import Blueprint, g, jsonify, request
from backend.ai_service import AIServiceError, is_ai_configured
from backend.auth import login_required
from backend.database import db
from backend.notes_service import (
    create_ai_flashcards,
    create_ai_note,
    explain_concept_simple,
    process_chat_message,
    update_flashcard_status,
)
from backend.quiz_service import analyze_weak_topics, create_ai_quiz, submit_quiz_attempt
from models.study_models import ChatHistory, Flashcard, Note, Quiz, QuizAttempt

study_bp = Blueprint("study", __name__, url_prefix="/api")


@study_bp.route("/ai/status", methods=["GET"])
@login_required
def ai_status():
    return jsonify({"configured": is_ai_configured()})


# --- NOTES ---
@study_bp.route("/notes", methods=["GET"])
@login_required
def list_notes():
    q = (request.args.get("q") or "").strip()
    note_type = (request.args.get("note_type") or "").strip()
    query = Note.query.filter_by(user_id=g.user.id)
    if note_type:
        query = query.filter_by(note_type=note_type)
    if q:
        like = f"%{q}%"
        query = query.filter(
            (Note.title.ilike(like)) | (Note.content.ilike(like)) | (Note.subject.ilike(like)) | (Note.topic.ilike(like))
        )
    notes = query.order_by(Note.updated_at.desc()).all()
    return jsonify({"notes": [n.to_dict() for n in notes]})


@study_bp.route("/notes/generate", methods=["POST"])
@login_required
def generate_note_endpoint():
    data = request.get_json(silent=True) or {}
    try:
        note = create_ai_note(
            user_id=g.user.id,
            material_id=data.get("material_id"),
            note_type=data.get("note_type", "short"),
            subject=data.get("subject", "General"),
            topic=data.get("topic", ""),
            language=data.get("language") or g.user.preferred_language or "English",
            custom_text=data.get("custom_text"),
            title=data.get("title"),
            youtube_url=data.get("youtube_url"),
        )
        return jsonify({"message": "Smart notes generated and saved.", "note": note.to_dict()}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except AIServiceError as exc:
        return jsonify({"error": str(exc)}), exc.status_code


@study_bp.route("/notes/<int:note_id>", methods=["PUT"])
@login_required
def update_note(note_id: int):
    note = Note.query.filter_by(id=note_id, user_id=g.user.id).first()
    if not note:
        return jsonify({"error": "Note not found."}), 404
    data = request.get_json(silent=True) or {}
    if "title" in data and data["title"].strip():
        note.title = data["title"].strip()[:255]
    if "content" in data:
        note.content = data["content"]
    if "subject" in data:
        note.subject = (data["subject"] or "General")[:120]
    if "topic" in data:
        note.topic = (data["topic"] or "")[:180]
    db.session.commit()
    return jsonify({"message": "Note updated.", "note": note.to_dict()})


@study_bp.route("/notes/<int:note_id>", methods=["DELETE"])
@login_required
def delete_note(note_id: int):
    note = Note.query.filter_by(id=note_id, user_id=g.user.id).first()
    if not note:
        return jsonify({"error": "Note not found."}), 404
    db.session.delete(note)
    db.session.commit()
    return jsonify({"message": "Note deleted."})


# --- FLASHCARDS ---
@study_bp.route("/flashcards", methods=["GET"])
@login_required
def list_flashcards():
    topic = (request.args.get("topic") or "").strip()
    status = (request.args.get("status") or "").strip()
    query = Flashcard.query.filter_by(user_id=g.user.id)
    if topic:
        query = query.filter(Flashcard.topic.ilike(f"%{topic}%"))
    if status in ("new", "understood", "revision"):
        query = query.filter_by(status=status)
    cards = query.order_by(Flashcard.created_at.desc()).all()
    topics = sorted({c.topic for c in Flashcard.query.filter_by(user_id=g.user.id).all()})
    return jsonify({"flashcards": [c.to_dict() for c in cards], "topics": topics})


@study_bp.route("/flashcards/generate", methods=["POST"])
@login_required
def generate_flashcards_endpoint():
    data = request.get_json(silent=True) or {}
    try:
        cards = create_ai_flashcards(
            user_id=g.user.id,
            material_id=data.get("material_id"),
            subject=data.get("subject", "General"),
            topic=data.get("topic", ""),
            count=int(data.get("count", 8)),
            language=data.get("language") or g.user.preferred_language or "English",
            custom_text=data.get("custom_text"),
        )
        return jsonify({
            "message": f"Generated {len(cards)} flashcards.",
            "flashcards": [c.to_dict() for c in cards],
        }), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except AIServiceError as exc:
        return jsonify({"error": str(exc)}), exc.status_code


@study_bp.route("/flashcards/<int:card_id>/status", methods=["PATCH"])
@login_required
def patch_flashcard_status(card_id: int):
    data = request.get_json(silent=True) or {}
    try:
        card = update_flashcard_status(g.user.id, card_id, data.get("status", ""))
        if not card:
            return jsonify({"error": "Flashcard not found."}), 404
        return jsonify({"message": "Flashcard status updated.", "flashcard": card.to_dict()})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@study_bp.route("/flashcards/<int:card_id>", methods=["DELETE"])
@login_required
def delete_flashcard(card_id: int):
    card = Flashcard.query.filter_by(id=card_id, user_id=g.user.id).first()
    if not card:
        return jsonify({"error": "Flashcard not found."}), 404
    db.session.delete(card)
    db.session.commit()
    return jsonify({"message": "Flashcard deleted."})


# --- QUIZZES ---
@study_bp.route("/quizzes", methods=["GET"])
@login_required
def list_quizzes():
    quizzes = Quiz.query.filter_by(user_id=g.user.id).order_by(Quiz.created_at.desc()).all()
    attempts = QuizAttempt.query.filter_by(user_id=g.user.id).order_by(QuizAttempt.completed_at.desc()).limit(25).all()
    return jsonify({
        "quizzes": [q.to_dict(include_questions=False) for q in quizzes],
        "attempts": [a.to_dict() for a in attempts],
    })


@study_bp.route("/quizzes/<int:quiz_id>", methods=["GET"])
@login_required
def get_quiz(quiz_id: int):
    quiz = Quiz.query.filter_by(id=quiz_id, user_id=g.user.id).first()
    if not quiz:
        return jsonify({"error": "Quiz not found."}), 404
    return jsonify({"quiz": quiz.to_dict(include_questions=True, include_answers=False)})


@study_bp.route("/quizzes/generate", methods=["POST"])
@login_required
def generate_quiz_endpoint():
    data = request.get_json(silent=True) or {}
    try:
        quiz = create_ai_quiz(
            user_id=g.user.id,
            material_id=data.get("material_id"),
            title=data.get("title"),
            subject=data.get("subject", "General"),
            topic=data.get("topic", ""),
            difficulty=data.get("difficulty", "Medium"),
            count=int(data.get("count", 5)),
            language=data.get("language") or g.user.preferred_language or "English",
            custom_text=data.get("custom_text"),
        )
        return jsonify({
            "message": "Quiz generated successfully.",
            "quiz": quiz.to_dict(include_questions=True, include_answers=False),
        }), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except AIServiceError as exc:
        return jsonify({"error": str(exc)}), exc.status_code


@study_bp.route("/quizzes/<int:quiz_id>/submit", methods=["POST"])
@login_required
def submit_quiz_endpoint(quiz_id: int):
    data = request.get_json(silent=True) or {}
    try:
        result = submit_quiz_attempt(
            user_id=g.user.id,
            quiz_id=quiz_id,
            answers=data.get("answers") or {},
            time_taken_seconds=data.get("time_taken_seconds", 0),
        )
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@study_bp.route("/weak-topics", methods=["GET"])
@login_required
def weak_topics_endpoint():
    return jsonify(analyze_weak_topics(g.user.id))


# --- CHATBOT & EXPLAIN IN MY LANGUAGE ---
@study_bp.route("/chat/history", methods=["GET"])
@login_required
def get_chat_history():
    session_id = (request.args.get("session_id") or "default").strip()[:64]
    rows = (
        ChatHistory.query.filter_by(user_id=g.user.id, session_id=session_id)
        .order_by(ChatHistory.created_at.asc())
        .all()
    )
    return jsonify({"messages": [r.to_dict() for r in rows]})


@study_bp.route("/chat/history", methods=["DELETE"])
@login_required
def clear_chat_history():
    session_id = (request.args.get("session_id") or "default").strip()[:64]
    ChatHistory.query.filter_by(user_id=g.user.id, session_id=session_id).delete()
    db.session.commit()
    return jsonify({"message": "Chat history cleared."})


@study_bp.route("/chat/ask", methods=["POST"])
@login_required
def ask_chatbot():
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "Please enter a question."}), 400
    try:
        result = process_chat_message(
            user_id=g.user.id,
            message=message,
            material_id=data.get("material_id"),
            session_id=(data.get("session_id") or "default").strip()[:64],
            language=data.get("language") or g.user.preferred_language or "English",
        )
        return jsonify(result)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except AIServiceError as exc:
        return jsonify({"error": str(exc)}), exc.status_code


@study_bp.route("/explain", methods=["POST"])
@login_required
def explain_concept():
    data = request.get_json(silent=True) or {}
    concept = (data.get("concept") or "").strip()
    if not concept:
        return jsonify({"error": "Please enter a concept or topic to explain."}), 400
    language = data.get("language") or g.user.preferred_language or "Simple English"
    try:
        explanation = explain_concept_simple(
            user_id=g.user.id,
            concept=concept,
            language=language,
            material_id=data.get("material_id"),
        )
        return jsonify({"concept": concept, "language": language, "explanation": explanation})
    except AIServiceError as exc:
        return jsonify({"error": str(exc)}), exc.status_code
