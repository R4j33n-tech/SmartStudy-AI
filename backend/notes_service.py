from backend.ai_service import (
    AIServiceError,
    answer_study_question,
    explain_in_language,
    generate_flashcards,
    generate_notes,
    generate_notes_from_youtube,
)
from backend.database import db, record_daily_progress
from models.study_models import ChatHistory, Flashcard, Note, RevisionTopic, StudyMaterial


def _resolve_source_text(user_id: int, material_id: int | None, custom_text: str | None) -> tuple[str, StudyMaterial | None]:
    material = None
    if material_id:
        material = StudyMaterial.query.filter_by(id=material_id, user_id=user_id).first()
        if not material:
            raise ValueError("Selected study material was not found.")
        text = (material.extracted_text or "").strip()
        if custom_text and custom_text.strip():
            text = f"{text}\n\nAdditional context:\n{custom_text.strip()}"
        return text, material

    text = (custom_text or "").strip()
    if not text:
        raise ValueError("Please select an uploaded study material or paste study content.")
    return text, None


def create_ai_note(
    user_id: int,
    material_id: int | None = None,
    note_type: str = "short",
    subject: str = "General",
    topic: str = "",
    language: str = "English",
    custom_text: str | None = None,
    title: str | None = None,
    youtube_url: str | None = None,
) -> Note:
    if youtube_url and (material_id or (custom_text or "").strip()):
        raise ValueError("Use one notes source at a time: YouTube link, uploaded material, or pasted text.")
    material = None
    effective_subject = subject or "General"
    if youtube_url:
        content = generate_notes_from_youtube(
            video_url=youtube_url,
            note_type=note_type,
            subject=effective_subject,
            topic=topic,
            language=language,
        )
    else:
        source_text, material = _resolve_source_text(user_id, material_id, custom_text)
        effective_subject = subject or (material.subject if material else "General") or "General"
        content = generate_notes(
            source_text=source_text,
            note_type=note_type,
            subject=effective_subject,
            topic=topic,
            language=language,
        )
    auto_title = (title or "").strip() or (
        f"{material.title} - {note_type.replace('_', ' ').title()}" if material else f"{(topic or effective_subject)} - YouTube ({note_type.replace('_', ' ').title()})" if youtube_url else f"{topic or effective_subject} ({note_type.replace('_', ' ').title()})"
    )
    note = Note(
        user_id=user_id,
        material_id=material.id if material else None,
        title=auto_title[:255],
        note_type=note_type,
        subject=effective_subject[:120],
        topic=(topic or "")[:180],
        language=language[:40],
        content=content,
        is_saved=True,
    )
    db.session.add(note)
    db.session.commit()
    record_daily_progress(user_id, notes_generated=1, study_minutes=10)
    return note


def create_ai_flashcards(
    user_id: int,
    material_id: int | None = None,
    subject: str = "General",
    topic: str = "",
    count: int = 8,
    language: str = "English",
    custom_text: str | None = None,
) -> list[Flashcard]:
    source_text, material = _resolve_source_text(user_id, material_id, custom_text)
    effective_subject = subject or (material.subject if material else "General") or "General"
    cards_data = generate_flashcards(
        source_text=source_text,
        subject=effective_subject,
        topic=topic,
        count=count,
        language=language,
    )
    created = []
    for item in cards_data:
        card = Flashcard(
            user_id=user_id,
            material_id=material.id if material else None,
            subject=effective_subject[:120],
            topic=item["topic"][:180],
            question=item["question"],
            answer=item["answer"],
            status="new",
        )
        db.session.add(card)
        created.append(card)
    db.session.commit()
    return created


def update_flashcard_status(user_id: int, card_id: int, status: str) -> Flashcard | None:
    if status not in ("new", "understood", "revision"):
        raise ValueError("Invalid flashcard status.")
    card = Flashcard.query.filter_by(id=card_id, user_id=user_id).first()
    if not card:
        return None
    card.status = status
    card.review_count = (card.review_count or 0) + 1

    if status == "revision":
        existing = RevisionTopic.query.filter_by(
            user_id=user_id, subject=card.subject or "General", topic=card.topic
        ).first()
        if not existing:
            db.session.add(
                RevisionTopic(
                    user_id=user_id,
                    subject=card.subject or "General",
                    topic=card.topic,
                    priority="medium",
                    mastery_score=55.0,
                    source="flashcard",
                    status="pending",
                )
            )
    db.session.commit()
    record_daily_progress(user_id, flashcards_reviewed=1, study_minutes=2)
    return card


def process_chat_message(
    user_id: int,
    message: str,
    material_id: int | None = None,
    session_id: str = "default",
    language: str = "English",
) -> dict:
    material = None
    material_text = None
    material_title = None
    if material_id:
        material = StudyMaterial.query.filter_by(id=material_id, user_id=user_id).first()
        if not material:
            raise ValueError("Selected study material not found.")
        material_text = material.extracted_text
        material_title = material.title

    recent = (
        ChatHistory.query.filter_by(user_id=user_id, session_id=session_id)
        .order_by(ChatHistory.created_at.desc())
        .limit(8)
        .all()
    )
    recent_dicts = [m.to_dict() for m in reversed(recent)]

    ai_reply = answer_study_question(
        question=message,
        material_text=material_text,
        material_title=material_title,
        recent_history=recent_dicts,
        language=language,
    )

    user_row = ChatHistory(
        user_id=user_id,
        material_id=material.id if material else None,
        session_id=session_id,
        role="user",
        language=language,
        message=message,
        grounded_in_material=bool(material_text),
    )
    bot_row = ChatHistory(
        user_id=user_id,
        material_id=material.id if material else None,
        session_id=session_id,
        role="assistant",
        language=language,
        message=ai_reply["answer"],
        grounded_in_material=ai_reply["grounded_in_material"],
    )
    db.session.add(user_row)
    db.session.add(bot_row)
    db.session.commit()
    record_daily_progress(user_id, study_minutes=3)

    return {
        "user_message": user_row.to_dict(),
        "assistant_message": bot_row.to_dict(),
        "follow_up_questions": ai_reply.get("follow_up_questions", []),
    }


def explain_concept_simple(user_id: int, concept: str, language: str, material_id: int | None = None) -> str:
    context_text = ""
    if material_id:
        material = StudyMaterial.query.filter_by(id=material_id, user_id=user_id).first()
        if material:
            context_text = material.extracted_text or ""
    explanation = explain_in_language(concept=concept, language=language, context_text=context_text)
    record_daily_progress(user_id, study_minutes=5)
    return explanation
