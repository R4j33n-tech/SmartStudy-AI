from collections import defaultdict
from datetime import date, timedelta
from backend.ai_service import generate_quiz
from backend.database import db, record_daily_progress
from backend.notes_service import _resolve_source_text
from models.study_models import Quiz, QuizAttempt, QuizQuestion, RevisionTopic


def create_ai_quiz(
    user_id: int,
    material_id: int | None = None,
    title: str | None = None,
    subject: str = "General",
    topic: str = "",
    difficulty: str = "Medium",
    count: int = 5,
    language: str = "English",
    custom_text: str | None = None,
) -> Quiz:
    source_text, material = _resolve_source_text(user_id, material_id, custom_text)
    effective_subject = subject or (material.subject if material else "General") or "General"
    if difficulty not in ("Easy", "Medium", "Hard"):
        difficulty = "Medium"

    questions_data = generate_quiz(
        source_text=source_text,
        subject=effective_subject,
        topic=topic,
        difficulty=difficulty,
        count=count,
        language=language,
    )
    quiz_title = (title or "").strip() or (
        f"{material.title} ({difficulty} Quiz)" if material else f"{topic or effective_subject} ({difficulty} Quiz)"
    )
    quiz = Quiz(
        user_id=user_id,
        material_id=material.id if material else None,
        title=quiz_title[:255],
        subject=effective_subject[:120],
        topic=(topic or effective_subject)[:180],
        difficulty=difficulty,
        time_limit_seconds=max(120, len(questions_data) * 90),
        question_count=len(questions_data),
    )
    db.session.add(quiz)
    db.session.flush()

    for q in questions_data:
        db.session.add(
            QuizQuestion(
                quiz_id=quiz.id,
                question_text=q["question_text"],
                option_a=q["option_a"],
                option_b=q["option_b"],
                option_c=q["option_c"],
                option_d=q["option_d"],
                correct_option=q["correct_option"],
                explanation=q["explanation"],
                topic=q["topic"],
            )
        )

    db.session.commit()
    return quiz


def submit_quiz_attempt(
    user_id: int,
    quiz_id: int,
    answers: dict[str, str],
    time_taken_seconds: int = 0,
) -> dict:
    quiz = Quiz.query.filter_by(id=quiz_id, user_id=user_id).first()
    if not quiz:
        raise ValueError("Quiz not found.")

    questions = QuizQuestion.query.filter_by(quiz_id=quiz.id).all()
    if not questions:
        raise ValueError("This quiz has no questions.")

    score = 0
    topic_stats = defaultdict(lambda: {"correct": 0, "total": 0})
    graded_answers = []

    for q in questions:
        selected = str(answers.get(str(q.id), "") or "").strip().upper()[:1]
        is_correct = selected == q.correct_option
        if is_correct:
            score += 1
        t = q.topic or quiz.topic or quiz.subject or "General"
        topic_stats[t]["total"] += 1
        if is_correct:
            topic_stats[t]["correct"] += 1

        graded_answers.append({
            "question_id": q.id,
            "question_text": q.question_text,
            "selected_option": selected,
            "correct_option": q.correct_option,
            "is_correct": is_correct,
            "explanation": q.explanation or "",
            "topic": t,
            "options": {
                "A": q.option_a,
                "B": q.option_b,
                "C": q.option_c,
                "D": q.option_d,
            },
        })

    total = len(questions)
    percentage = round((score / total) * 100, 2) if total else 0.0

    weak_topics = []
    strong_topics = []
    for t_name, st in topic_stats.items():
        acc = round((st["correct"] / st["total"]) * 100, 2)
        if acc < 65:
            weak_topics.append({"topic": t_name, "accuracy": acc})
            _upsert_revision_topic(user_id, quiz.subject or "General", t_name, acc)
        elif acc >= 80:
            strong_topics.append({"topic": t_name, "accuracy": acc})

    attempt = QuizAttempt(
        quiz_id=quiz.id,
        user_id=user_id,
        score=score,
        total_questions=total,
        percentage=percentage,
        time_taken_seconds=max(0, int(time_taken_seconds or 0)),
        answers_json=graded_answers,
        weak_topics_json=weak_topics,
    )
    db.session.add(attempt)
    db.session.commit()

    record_daily_progress(
        user_id,
        quizzes_completed=1,
        topics_completed=len(strong_topics),
        study_minutes=max(5, int((time_taken_seconds or 180) // 60)),
    )

    return {
        "attempt": attempt.to_dict(),
        "graded_answers": graded_answers,
        "weak_topics": weak_topics,
        "strong_topics": strong_topics,
    }


def _upsert_revision_topic(user_id: int, subject: str, topic: str, accuracy: float) -> None:
    existing = RevisionTopic.query.filter_by(user_id=user_id, subject=subject, topic=topic).first()
    priority = "high" if accuracy < 45 else "medium"
    next_date = date.today() + timedelta(days=1 if accuracy < 45 else 2)
    if existing:
        existing.mastery_score = accuracy
        existing.priority = priority
        if existing.status == "completed":
            existing.status = "pending"
        existing.next_revision_date = next_date
    else:
        db.session.add(
            RevisionTopic(
                user_id=user_id,
                subject=subject[:120],
                topic=topic[:180],
                priority=priority,
                mastery_score=accuracy,
                source="quiz",
                status="pending",
                next_revision_date=next_date,
                notes="Added automatically from quiz practice to strengthen mastery.",
            )
        )


def analyze_weak_topics(user_id: int) -> dict:
    """
    Analyze student quiz performance in an encouraging, constructive way.
    Returns strong topics, topics needing revision, weak/focus topics, subject breakdown, and recommendations.
    """
    attempts = (
        QuizAttempt.query.filter_by(user_id=user_id)
        .order_by(QuizAttempt.completed_at.desc())
        .all()
    )
    if not attempts:
        return {
            "has_data": False,
            "strong_topics": [],
            "needs_revision": [],
            "focus_topics": [],
            "subject_performance": [],
            "suggestions": [
                "Take your first AI quiz from any uploaded study material to unlock personalized topic insights!"
            ],
        }

    topic_totals = defaultdict(lambda: {"correct": 0, "total": 0, "subject": "General"})
    subject_totals = defaultdict(lambda: {"correct": 0, "total": 0, "attempts": 0})

    for att in attempts:
        subj = att.quiz.subject if att.quiz and att.quiz.subject else "General"
        subject_totals[subj]["correct"] += att.score
        subject_totals[subj]["total"] += att.total_questions
        subject_totals[subj]["attempts"] += 1

        for ans in (att.answers_json or []):
            t = ans.get("topic") or subj
            topic_totals[t]["total"] += 1
            topic_totals[t]["subject"] = subj
            if ans.get("is_correct"):
                topic_totals[t]["correct"] += 1

    strong = []
    needs_revision = []
    focus = []

    for t_name, st in topic_totals.items():
        if st["total"] == 0:
            continue
        acc = round((st["correct"] / st["total"]) * 100, 1)
        entry = {
            "topic": t_name,
            "subject": st["subject"],
            "accuracy": acc,
            "questions_answered": st["total"],
        }
        if acc >= 80:
            entry["encouragement"] = "Great mastery! Keep it sharp with occasional quick reviews."
            strong.append(entry)
        elif acc >= 60:
            entry["encouragement"] = "You're making solid progress—one focused revision session will lock this in."
            needs_revision.append(entry)
        else:
            entry["encouragement"] = "Great opportunity for growth! Try simple-language notes and a 5-question practice round."
            focus.append(entry)

    strong.sort(key=lambda x: -x["accuracy"])
    needs_revision.sort(key=lambda x: x["accuracy"])
    focus.sort(key=lambda x: x["accuracy"])

    subject_perf = []
    for subj, st in subject_totals.items():
        acc = round((st["correct"] / st["total"]) * 100, 1) if st["total"] else 0.0
        subject_perf.append({
            "subject": subj,
            "accuracy": acc,
            "attempts": st["attempts"],
            "status": "Strong" if acc >= 80 else ("Developing" if acc >= 60 else "Focus Area"),
        })
    subject_perf.sort(key=lambda x: -x["accuracy"])

    suggestions = []
    for item in focus[:3]:
        suggestions.append(
            f"Review '{item['topic']}' ({item['subject']}) using Explain in My Language or Short Notes, then retake a medium quiz."
        )
    for item in needs_revision[:2]:
        suggestions.append(
            f"Schedule a 20-minute flashcard sprint for '{item['topic']}' to push accuracy above 80%."
        )
    if not suggestions and strong:
        suggestions.append(
            f"Awesome consistency! Challenge yourself with a Hard difficulty quiz on '{strong[0]['topic']}'."
        )

    return {
        "has_data": True,
        "strong_topics": strong,
        "needs_revision": needs_revision,
        "focus_topics": focus,
        "subject_performance": subject_perf,
        "suggestions": suggestions,
    }
