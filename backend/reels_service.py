import os
import secrets
from datetime import date
from flask import current_app
from werkzeug.utils import secure_filename

from backend.database import db, record_daily_progress
from backend.recommendation_service import record_interest_signal
from models.reel_models import (
    CreatorProfile,
    Reel,
    ReelCategory,
    ReelComment,
    ReelLike,
    ReelQuizAttempt,
    ReelQuizQuestion,
    ReelSave,
    ReelView,
    UserFollow,
)
from models.study_models import UserProgress
from models.user import User


def get_or_create_creator_profile(user: User) -> CreatorProfile:
    if user.creator_profile:
        return user.creator_profile
    profile = CreatorProfile(
        user_id=user.id,
        display_name=user.full_name,
        headline="Educational Creator",
        bio=user.bio or "Sharing educational micro-lessons on SmartReels.",
    )
    db.session.add(profile)
    db.session.commit()
    return profile


def save_uploaded_reel(
    user: User,
    video_file,
    title: str,
    category_id: int,
    description: str = "",
    hashtags: str = "",
    captions_text: str = "",
    difficulty: str = "Beginner",
    language: str = "English",
    duration_seconds: int = 60,
    is_published: bool = True,
    thumbnail_file=None,
    quiz_questions: list[dict] | None = None,
) -> Reel:
    if not video_file or not video_file.filename:
        raise ValueError("Video file is required.")

    ext = video_file.filename.rsplit(".", 1)[-1].lower() if "." in video_file.filename else ""
    if ext not in current_app.config["ALLOWED_VIDEO_EXTENSIONS"]:
        raise ValueError("Allowed video formats: mp4, webm, mov.")

    video_file.seek(0, os.SEEK_END)
    size = video_file.tell()
    video_file.seek(0)
    if size <= 0:
        raise ValueError("Uploaded video is empty.")
    if size > current_app.config["MAX_VIDEO_SIZE_BYTES"]:
        raise ValueError("Video exceeds maximum upload size limit.")

    category = db.session.get(ReelCategory, category_id)
    if not category:
        raise ValueError("Selected educational category does not exist.")

    os.makedirs(current_app.config["VIDEOS_UPLOAD_FOLDER"], exist_ok=True)
    safe_vid = secure_filename(video_file.filename) or f"reel.{ext}"
    vid_name = f"reel_u{user.id}_{secrets.token_hex(8)}_{safe_vid}"
    vid_path = os.path.join(current_app.config["VIDEOS_UPLOAD_FOLDER"], vid_name)
    video_file.save(vid_path)
    video_url = f"/uploads/videos/{vid_name}"

    thumb_url = ""
    if thumbnail_file and thumbnail_file.filename:
        t_ext = thumbnail_file.filename.rsplit(".", 1)[-1].lower() if "." in thumbnail_file.filename else ""
        if t_ext in current_app.config["ALLOWED_IMAGE_EXTENSIONS"]:
            os.makedirs(current_app.config["THUMBNAILS_UPLOAD_FOLDER"], exist_ok=True)
            t_name = f"thumb_u{user.id}_{secrets.token_hex(6)}.{t_ext}"
            thumbnail_file.save(os.path.join(current_app.config["THUMBNAILS_UPLOAD_FOLDER"], t_name))
            thumb_url = f"/uploads/thumbnails/{t_name}"

    creator = get_or_create_creator_profile(user)
    reel = Reel(
        creator_id=creator.id,
        category_id=category.id,
        title=title.strip()[:200],
        description=description.strip(),
        hashtags=hashtags.strip()[:255],
        video_url=video_url,
        thumbnail_url=thumb_url,
        captions_text=captions_text.strip(),
        duration_seconds=max(5, min(600, int(duration_seconds or 60))),
        difficulty=difficulty[:40],
        language=language[:40],
        is_published=bool(is_published),
    )
    db.session.add(reel)
    db.session.flush()

    if quiz_questions:
        for q in quiz_questions[:3]:
            if q.get("question_text") and q.get("option_a") and q.get("option_b"):
                correct = str(q.get("correct_option", "A")).strip().upper()[:1]
                if correct not in ("A", "B", "C", "D"):
                    correct = "A"
                db.session.add(
                    ReelQuizQuestion(
                        reel_id=reel.id,
                        question_text=str(q["question_text"]).strip(),
                        option_a=str(q.get("option_a", "")).strip()[:400],
                        option_b=str(q.get("option_b", "")).strip()[:400],
                        option_c=str(q.get("option_c", "None of these")).strip()[:400],
                        option_d=str(q.get("option_d", "All of these")).strip()[:400],
                        correct_option=correct,
                        explanation=str(q.get("explanation", "")).strip(),
                    )
                )

    db.session.commit()
    return reel


def toggle_reel_like(user_id: int, reel_id: int) -> dict:
    reel = db.session.get(Reel, reel_id)
    if not reel:
        raise ValueError("Reel not found.")
    existing = ReelLike.query.filter_by(reel_id=reel_id, user_id=user_id).first()
    if existing:
        db.session.delete(existing)
        reel.likes_count = max(0, (reel.likes_count or 0) - 1)
        liked = False
    else:
        db.session.add(ReelLike(reel_id=reel_id, user_id=user_id))
        reel.likes_count = (reel.likes_count or 0) + 1
        liked = True
        record_interest_signal(
            user_id,
            reel.category.name if reel.category else reel.title,
            category_id=reel.category_id,
            delta=1.5,
            source="like",
        )
    db.session.commit()
    return {"liked": liked, "likes_count": reel.likes_count}


def toggle_reel_save(user_id: int, reel_id: int) -> dict:
    reel = db.session.get(Reel, reel_id)
    if not reel:
        raise ValueError("Reel not found.")
    existing = ReelSave.query.filter_by(reel_id=reel_id, user_id=user_id).first()
    if existing:
        db.session.delete(existing)
        reel.saves_count = max(0, (reel.saves_count or 0) - 1)
        saved = False
    else:
        db.session.add(ReelSave(reel_id=reel_id, user_id=user_id))
        reel.saves_count = (reel.saves_count or 0) + 1
        saved = True
        record_interest_signal(
            user_id,
            reel.category.name if reel.category else reel.title,
            category_id=reel.category_id,
            delta=3.5,
            source="save",
        )
    db.session.commit()
    return {"saved": saved, "saves_count": reel.saves_count}


def record_reel_watch(
    user_id: int,
    reel_id: int,
    watch_duration_seconds: int = 0,
    completed: bool = False,
    not_interested: bool = False,
) -> dict:
    reel = db.session.get(Reel, reel_id)
    if not reel:
        raise ValueError("Reel not found.")

    view = ReelView.query.filter_by(reel_id=reel_id, user_id=user_id).first()
    is_new_view = view is None
    if not view:
        view = ReelView(
            reel_id=reel_id,
            user_id=user_id,
            watch_duration_seconds=max(0, int(watch_duration_seconds)),
            completed=bool(completed),
            not_interested=bool(not_interested),
        )
        db.session.add(view)
        reel.views_count = (reel.views_count or 0) + 1
        if reel.creator:
            reel.creator.total_views = (reel.creator.total_views or 0) + 1
    else:
        view.watch_duration_seconds = max(view.watch_duration_seconds or 0, int(watch_duration_seconds))
        if completed:
            view.completed = True
        if not_interested:
            view.not_interested = True

    db.session.commit()

    cat_name = reel.category.name if reel.category else reel.title
    if not_interested:
        record_interest_signal(user_id, cat_name, category_id=reel.category_id, delta=-4.0, source="not_interested")
    elif completed:
        record_interest_signal(user_id, cat_name, category_id=reel.category_id, delta=3.0, source="watch")
        record_daily_progress(user_id, reels_watched=1 if is_new_view else 0, study_minutes=max(1, watch_duration_seconds // 60))
    elif watch_duration_seconds >= 10:
        record_interest_signal(user_id, cat_name, category_id=reel.category_id, delta=1.5, source="watch")
        if is_new_view:
            record_daily_progress(user_id, reels_watched=1, study_minutes=1)

    today_row = UserProgress.query.filter_by(user_id=user_id, activity_date=date.today()).first()
    return {
        "views_count": reel.views_count,
        "today_study_minutes": today_row.study_minutes if today_row else 0,
    }


def submit_reel_mini_quiz(user_id: int, reel_id: int, answers: dict) -> dict:
    reel = db.session.get(Reel, reel_id)
    if not reel:
        raise ValueError("Reel not found.")
    questions = ReelQuizQuestion.query.filter_by(reel_id=reel_id).all()
    if not questions:
        raise ValueError("No mini quiz attached to this reel.")

    score = 0
    details = []
    for q in questions:
        selected = str(answers.get(str(q.id), "") or "").strip().upper()[:1]
        ok = selected == q.correct_option
        if ok:
            score += 1
        details.append({
            "question_id": q.id,
            "selected_option": selected,
            "correct_option": q.correct_option,
            "is_correct": ok,
            "explanation": q.explanation or "",
        })

    attempt = ReelQuizAttempt(
        reel_id=reel_id,
        user_id=user_id,
        score=score,
        total_questions=len(questions),
        answers_json=details,
    )
    db.session.add(attempt)
    db.session.commit()

    record_interest_signal(
        user_id,
        reel.category.name if reel.category else reel.title,
        category_id=reel.category_id,
        delta=2.5,
        source="quiz",
    )
    record_daily_progress(user_id, quizzes_completed=1, study_minutes=2)

    return {
        "score": score,
        "total_questions": len(questions),
        "details": details,
    }


def toggle_follow_creator(user_id: int, creator_id: int) -> dict:
    creator = db.session.get(CreatorProfile, creator_id)
    if not creator:
        raise ValueError("Creator not found.")
    existing = UserFollow.query.filter_by(follower_id=user_id, creator_id=creator_id).first()
    if existing:
        db.session.delete(existing)
        creator.followers_count = max(0, (creator.followers_count or 0) - 1)
        following = False
    else:
        db.session.add(UserFollow(follower_id=user_id, creator_id=creator_id))
        creator.followers_count = (creator.followers_count or 0) + 1
        following = True
    db.session.commit()
    return {"following": following, "followers_count": creator.followers_count}


def add_reel_comment(user_id: int, reel_id: int, comment_text: str) -> ReelComment:
    reel = db.session.get(Reel, reel_id)
    if not reel:
        raise ValueError("Reel not found.")
    text = (comment_text or "").strip()
    if not text:
        raise ValueError("Comment cannot be empty.")
    comment = ReelComment(reel_id=reel_id, user_id=user_id, comment_text=text[:1000])
    reel.comments_count = (reel.comments_count or 0) + 1
    db.session.add(comment)
    db.session.commit()
    return comment
