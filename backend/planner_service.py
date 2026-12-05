from datetime import date, datetime, timedelta, timezone
from backend.database import db, record_daily_progress
from backend.quiz_service import analyze_weak_topics
from models.study_models import (
    Flashcard,
    Note,
    QuizAttempt,
    RevisionTopic,
    StudyMaterial,
    StudyPlan,
    StudyTask,
    UserProgress,
)
from models.user import User


def create_personalized_study_plan(
    user_id: int,
    title: str,
    exam_date_str: str,
    subjects: list[str],
    topics: list[str],
    daily_hours: float = 2.0,
    availability_notes: str = "",
) -> StudyPlan:
    try:
        exam_date = date.fromisoformat(exam_date_str)
    except ValueError as exc:
        raise ValueError("Invalid exam date format. Use YYYY-MM-DD.") from exc

    today = date.today()
    days_until_exam = (exam_date - today).days
    if days_until_exam < 1:
        raise ValueError("Exam date must be in the future.")

    clean_subjects = [s.strip() for s in subjects if s and s.strip()] or ["General Study"]
    clean_topics = [t.strip() for t in topics if t and t.strip()] or [f"{s} Core Concepts" for s in clean_subjects]
    daily_hours = max(0.5, min(12.0, float(daily_hours or 2.0)))

    # Prioritize weak topics detected from quiz history
    weak_analysis = analyze_weak_topics(user_id)
    weak_names = {w["topic"].lower() for w in weak_analysis.get("focus_topics", [])}
    ordered_topics = sorted(
        clean_topics,
        key=lambda t: (0 if t.lower() in weak_names else 1, t.lower()),
    )

    # Mark previous active plans inactive or keep alongside; keep latest primary active
    plan = StudyPlan(
        user_id=user_id,
        title=(title or f"Exam Prep Plan ({exam_date.isoformat()})")[:255],
        exam_date=exam_date,
        subjects_json=clean_subjects,
        topics_json=ordered_topics,
        daily_hours=daily_hours,
        availability_notes=(availability_notes or "Daily focused sessions")[:255],
        is_active=True,
    )
    db.session.add(plan)
    db.session.flush()

    schedule_days = min(days_until_exam, 21)
    daily_minutes = int(daily_hours * 60)
    slots = ["Morning Focus", "Afternoon Practice", "Evening Revision"]
    task_idx = 0

    for day_offset in range(schedule_days):
        task_day = today + timedelta(days=day_offset)
        remaining_mins = daily_minutes
        slot_num = 0

        # Allocate 2-3 blocks per day depending on daily_hours
        while remaining_mins >= 25 and slot_num < 3:
            block_mins = min(remaining_mins, 60 if daily_minutes >= 90 else remaining_mins)
            topic_name = ordered_topics[task_idx % len(ordered_topics)]
            subject_name = clean_subjects[task_idx % len(clean_subjects)]
            is_weak = topic_name.lower() in weak_names

            # Every 4th block or last 2 days before exam -> revision or quiz
            if day_offset >= schedule_days - 2:
                t_type = "revision" if slot_num % 2 == 0 else "quiz"
                goal = f"Final exam revision & timed self-test on {topic_name}"
            elif is_weak or (task_idx % 4 == 3):
                t_type = "revision"
                goal = f"Targeted revision + active recall on {topic_name}"
            elif task_idx % 3 == 2:
                t_type = "quiz"
                goal = f"Practice MCQs and review explanations for {topic_name}"
            else:
                t_type = "study"
                goal = f"Deep study & smart notes for {topic_name}"

            db.session.add(
                StudyTask(
                    plan_id=plan.id,
                    user_id=user_id,
                    subject=subject_name[:120],
                    topic=topic_name[:180],
                    task_date=task_day,
                    time_slot=f"{slots[slot_num]} ({availability_notes})"[:60] if availability_notes else slots[slot_num],
                    duration_minutes=block_mins,
                    task_type=t_type,
                    goal_description=goal,
                )
            )
            remaining_mins -= block_mins
            slot_num += 1
            task_idx += 1

    db.session.commit()
    return plan


def toggle_task_completion(user_id: int, task_id: int, is_completed: bool) -> StudyTask | None:
    task = StudyTask.query.filter_by(id=task_id, user_id=user_id).first()
    if not task:
        return None
    was_completed = task.is_completed
    task.is_completed = bool(is_completed)
    task.completed_at = datetime.now(timezone.utc).replace(tzinfo=None) if is_completed else None
    db.session.commit()

    if is_completed and not was_completed:
        record_daily_progress(
            user_id,
            tasks_completed=1,
            topics_completed=1,
            study_minutes=task.duration_minutes or 30,
        )
    return task


def get_progress_analytics(user_id: int) -> dict:
    user = db.session.get(User, user_id)
    total_materials = StudyMaterial.query.filter_by(user_id=user_id).count()
    total_notes = Note.query.filter_by(user_id=user_id).count()
    total_flashcards = Flashcard.query.filter_by(user_id=user_id).count()
    understood_cards = Flashcard.query.filter_by(user_id=user_id, status="understood").count()

    attempts = QuizAttempt.query.filter_by(user_id=user_id).order_by(QuizAttempt.completed_at.asc()).all()
    quizzes_completed = len(attempts)
    avg_quiz_score = round(sum(float(a.percentage or 0) for a in attempts) / quizzes_completed, 1) if quizzes_completed else 0.0

    total_tasks = StudyTask.query.filter_by(user_id=user_id).count()
    completed_tasks = StudyTask.query.filter_by(user_id=user_id, is_completed=True).count()

    revision_total = RevisionTopic.query.filter_by(user_id=user_id).count()
    revision_completed = RevisionTopic.query.filter_by(user_id=user_id, status="completed").count()

    # Weekly progress (last 7 days)
    today = date.today()
    week_days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    progress_rows = UserProgress.query.filter(
        UserProgress.user_id == user_id,
        UserProgress.activity_date >= week_days[0],
    ).all()
    by_day = {r.activity_date: r for r in progress_rows}

    weekly_chart = []
    total_topics_completed = 0
    for d in week_days:
        row = by_day.get(d)
        topics_c = row.topics_completed if row else 0
        total_topics_completed += topics_c
        weekly_chart.append({
            "date": d.isoformat(),
            "label": d.strftime("%a"),
            "study_minutes": row.study_minutes if row else 0,
            "tasks_completed": row.tasks_completed if row else 0,
            "quizzes_completed": row.quizzes_completed if row else 0,
            "notes_generated": row.notes_generated if row else 0,
            "reels_watched": row.reels_watched if row else 0,
        })

    # Also sum all-time topics completed
    all_progress = UserProgress.query.filter_by(user_id=user_id).all()
    all_topics_completed = sum(r.topics_completed or 0 for r in all_progress)
    today_row = by_day.get(today)
    today_study_minutes = today_row.study_minutes if today_row else 0

    weak_analysis = analyze_weak_topics(user_id)

    upcoming_tasks = (
        StudyTask.query.filter(
            StudyTask.user_id == user_id,
            StudyTask.is_completed == False,  # noqa: E712
            StudyTask.task_date >= today,
        )
        .order_by(StudyTask.task_date.asc())
        .limit(6)
        .all()
    )

    recent_materials = StudyMaterial.query.filter_by(user_id=user_id).order_by(StudyMaterial.created_at.desc()).limit(3).all()
    recent_notes = Note.query.filter_by(user_id=user_id).order_by(Note.created_at.desc()).limit(3).all()
    recent_activities = []
    for m in recent_materials:
        recent_activities.append({
            "type": "upload",
            "title": f"Uploaded {m.title}",
            "subtitle": f"{m.subject or 'General'} • {m.file_type}",
            "timestamp": m.created_at.isoformat() if m.created_at else None,
        })
    for n in recent_notes:
        recent_activities.append({
            "type": "note",
            "title": f"Generated {n.title}",
            "subtitle": f"{n.note_type.replace('_', ' ').title()} • {n.language}",
            "timestamp": n.created_at.isoformat() if n.created_at else None,
        })
    for att in reversed(attempts[-3:]):
        recent_activities.append({
            "type": "quiz",
            "title": f"Completed {att.quiz.title if att.quiz else 'Quiz'}",
            "subtitle": f"Score: {att.score}/{att.total_questions} ({float(att.percentage or 0)}%)",
            "timestamp": att.completed_at.isoformat() if att.completed_at else None,
        })
    recent_activities.sort(key=lambda x: x["timestamp"] or "", reverse=True)

    return {
        "summary": {
            "total_materials": total_materials,
            "notes_generated": total_notes,
            "total_flashcards": total_flashcards,
            "understood_flashcards": understood_cards,
            "quizzes_completed": quizzes_completed,
            "average_quiz_score": avg_quiz_score,
            "study_streak": user.study_streak if user else 0,
            "topics_completed": all_topics_completed,
            "completed_tasks": completed_tasks,
            "total_tasks": total_tasks,
            "revision_completed": revision_completed,
            "revision_total": revision_total,
            "today_study_minutes": today_study_minutes,
            "daily_goal_mins": user.daily_learning_goal_mins if user else 30,
        },
        "weekly_chart": weekly_chart,
        "quiz_score_history": [
            {
                "title": a.quiz.title if a.quiz else f"Quiz #{a.quiz_id}",
                "percentage": float(a.percentage or 0),
                "date": a.completed_at.strftime("%b %d") if a.completed_at else "",
            }
            for a in attempts[-10:]
        ],
        "weak_analysis": weak_analysis,
        "upcoming_tasks": [t.to_dict() for t in upcoming_tasks],
        "recent_activities": recent_activities[:8],
        "recommended_topics": (
            [f["topic"] for f in weak_analysis.get("focus_topics", [])[:3]]
            + [n["topic"] for n in weak_analysis.get("needs_revision", [])[:2]]
        ) or ["Python Fundamentals", "Data Structures", "AI & Machine Learning", "Computer Networks"],
    }
