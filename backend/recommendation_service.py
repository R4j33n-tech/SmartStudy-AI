from collections import defaultdict
from datetime import datetime, timezone
from backend.database import db
from models.reel_models import (
    Reel,
    ReelCategory,
    ReelLike,
    ReelQuizAttempt,
    ReelSave,
    ReelView,
    UserFollow,
    UserInterest,
    UserSearchHistory,
    CreatorProfile,
)
from models.social_models import FriendRequest


def record_interest_signal(
    user_id: int,
    topic_keyword: str,
    category_id: int | None = None,
    delta: float = 1.0,
    source: str = "watch",
) -> None:
    """Update or insert a weighted user interest signal from meaningful learning actions."""
    kw = (topic_keyword or "").strip().lower()[:120]
    if not kw:
        return

    existing = UserInterest.query.filter_by(
        user_id=user_id, topic_keyword=kw, category_id=category_id
    ).first()
    if existing:
        new_score = max(0.0, min(100.0, float(existing.interest_score or 0) + delta))
        existing.interest_score = round(new_score, 2)
        existing.source = source[:40]
        existing.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    elif delta > 0:
        db.session.add(
            UserInterest(
                user_id=user_id,
                category_id=category_id,
                topic_keyword=kw,
                interest_score=round(min(100.0, delta), 2),
                source=source[:40],
            )
        )
    db.session.commit()


def record_search_interest(user_id: int, query_text: str, category_name: str | None = None) -> None:
    q = (query_text or "").strip()
    if not q:
        return
    db.session.add(
        UserSearchHistory(
            user_id=user_id,
            query_text=q[:255],
            category_name=category_name[:120] if category_name else None,
        )
    )
    matched_cat = None
    if category_name:
        matched_cat = ReelCategory.query.filter(ReelCategory.name.ilike(f"%{category_name}%")).first()
    else:
        matched_cat = ReelCategory.query.filter(ReelCategory.name.ilike(f"%{q}%")).first()

    record_interest_signal(
        user_id=user_id,
        topic_keyword=matched_cat.name if matched_cat else q,
        category_id=matched_cat.id if matched_cat else None,
        delta=3.0,
        source="search",
    )


def get_personalized_feed(
    user_id: int,
    feed_type: str = "for_you",
    category_slug: str = "",
    search_query: str = "",
    limit: int = 20,
) -> dict:
    """
    Rank educational reels using multi-signal learning personalization:
    - Selected interests & search history
    - Watch duration & video completion
    - Mini-quiz engagement & reinforcement needs
    - Saved & liked videos
    - Excludes reels marked 'Not Interested'
    """
    if search_query:
        record_search_interest(user_id, search_query, category_slug or None)

    base_query = Reel.query.filter_by(is_published=True)

    if category_slug:
        cat = ReelCategory.query.filter(
            (ReelCategory.slug == category_slug) | (ReelCategory.name.ilike(category_slug))
        ).first()
        if cat:
            base_query = base_query.filter_by(category_id=cat.id)

    if search_query:
        like = f"%{search_query}%"
        base_query = base_query.join(ReelCategory, Reel.category_id == ReelCategory.id).filter(
            (Reel.title.ilike(like))
            | (Reel.description.ilike(like))
            | (Reel.hashtags.ilike(like))
            | (ReelCategory.name.ilike(like))
        )

    if feed_type == "following":
        followed_ids = [
            f.creator_id for f in UserFollow.query.filter_by(follower_id=user_id).all()
        ]
        if not followed_ids:
            return {"reels": [], "recommended_topics": get_recommended_topics(user_id)}
        base_query = base_query.filter(Reel.creator_id.in_(followed_ids))
    elif feed_type == "saved":
        saved_ids = [
            s.reel_id for s in ReelSave.query.filter_by(user_id=user_id).all()
        ]
        if not saved_ids:
            return {"reels": [], "recommended_topics": get_recommended_topics(user_id)}
        base_query = base_query.filter(Reel.id.in_(saved_ids))
    elif feed_type == "friends":
        friendships = FriendRequest.query.filter(
            FriendRequest.status == "accepted",
            (FriendRequest.requester_id == user_id) | (FriendRequest.recipient_id == user_id),
        ).all()
        friend_ids = {
            row.recipient_id if row.requester_id == user_id else row.requester_id
            for row in friendships
        }
        creator_ids = [
            profile.id for profile in CreatorProfile.query.filter(CreatorProfile.user_id.in_(friend_ids)).all()
        ] if friend_ids else []
        if not creator_ids:
            return {"reels": [], "recommended_topics": get_recommended_topics(user_id)}
        base_query = base_query.filter(Reel.creator_id.in_(creator_ids))

    candidates = base_query.all()

    # Build user preference profile
    interests = UserInterest.query.filter_by(user_id=user_id).all()
    cat_scores = defaultdict(float)
    kw_scores = defaultdict(float)
    for item in interests:
        if item.category_id:
            cat_scores[item.category_id] += float(item.interest_score or 0)
        kw_scores[item.topic_keyword.lower()] += float(item.interest_score or 0)

    # Recent search terms add direct intent weight
    recent_searches = (
        UserSearchHistory.query.filter_by(user_id=user_id)
        .order_by(UserSearchHistory.created_at.desc())
        .limit(15)
        .all()
    )
    for idx, s in enumerate(recent_searches):
        recency_weight = max(0.5, 2.5 - (idx * 0.15))
        kw_scores[s.query_text.lower()] += recency_weight

    # Views & Not Interested exclusions
    views = ReelView.query.filter_by(user_id=user_id).all()
    not_interested_reels = {v.reel_id for v in views if v.not_interested}
    completed_reels = {v.reel_id for v in views if v.completed}

    # Mini quiz attempts: boost categories where user wants mastery or scored < 75%
    quiz_attempts = ReelQuizAttempt.query.filter_by(user_id=user_id).all()
    quiz_reel_ids = {qa.reel_id for qa in quiz_attempts}
    for qa in quiz_attempts:
        reel_obj = db.session.get(Reel, qa.reel_id)
        if reel_obj and qa.total_questions:
            acc = qa.score / qa.total_questions
            if acc < 0.75:
                cat_scores[reel_obj.category_id] += 4.0  # reinforce learning area
            else:
                cat_scores[reel_obj.category_id] += 2.0

    scored_reels = []
    for reel in candidates:
        if reel.id in not_interested_reels:
            continue

        if feed_type == "trending":
            score = (
                (reel.views_count * 0.5)
                + (reel.saves_count * 3.0)
                + (reel.likes_count * 1.5)
                + (reel.comments_count * 2.0)
            )
        else:
            score = 1.0
            score += cat_scores.get(reel.category_id, 0.0) * 2.2
            text_blob = f"{reel.title} {reel.description or ''} {reel.hashtags or ''} {reel.category.name if reel.category else ''}".lower()
            for kw, w in kw_scores.items():
                if kw and kw in text_blob:
                    score += w * 1.8

            # Meaningful educational quality signals (saves & quizzes weighted above raw likes)
            score += min(10.0, reel.saves_count * 0.6 + reel.views_count * 0.1 + reel.likes_count * 0.25)
            if reel.quiz_questions:
                score += 2.5

            # Prefer fresh unwatched reels slightly over already-completed ones
            if reel.id in completed_reels:
                score -= 3.5
            if reel.id in quiz_reel_ids:
                score -= 1.0

        scored_reels.append((score, reel.created_at, reel))

    scored_reels.sort(key=lambda x: (x[0], x[1]), reverse=True)
    top = [r.to_dict(current_user_id=user_id) for _, _, r in scored_reels[:limit]]

    return {
        "reels": top,
        "recommended_topics": get_recommended_topics(user_id),
    }


def get_recommended_topics(user_id: int) -> list[str]:
    interests = (
        UserInterest.query.filter_by(user_id=user_id)
        .order_by(UserInterest.interest_score.desc())
        .limit(8)
        .all()
    )
    topics = []
    for item in interests:
        label = item.category.name if item.category else item.topic_keyword.title()
        if label not in topics:
            topics.append(label)
    if not topics:
        topics = ["Python Programming", "Artificial Intelligence", "Cybersecurity", "Computer Networks", "Data Structures"]
    return topics[:6]


def reset_recommendation_history(user_id: int) -> None:
    UserInterest.query.filter_by(user_id=user_id).delete()
    UserSearchHistory.query.filter_by(user_id=user_id).delete()
    ReelView.query.filter_by(user_id=user_id, not_interested=True).update({"not_interested": False})
    db.session.commit()
