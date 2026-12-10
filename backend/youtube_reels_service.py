"""Discover and cache public, embeddable educational videos from YouTube."""

import json
import re
import secrets
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from flask import current_app
from werkzeug.security import generate_password_hash

from backend.database import db
from models.reel_models import CreatorProfile, Reel, ReelCategory
from models.user import User


_SEARCH_COOLDOWN_UNTIL: dict[int, float] = {}
_AUTO_VIDEO_LIMIT_PER_SUBJECT = 6


def _category_for_topic(topic: str) -> ReelCategory | None:
    normalized = (topic or "").strip().lower()
    if not normalized:
        return None

    category = ReelCategory.query.filter(
        (ReelCategory.slug == normalized.replace(" ", "-"))
        | (ReelCategory.name.ilike(f"%{normalized}%"))
    ).first()
    if category:
        return category

    aliases = {
        "physics": "science", "chemistry": "science", "biology": "science",
        "math": "mathematics", "algebra": "mathematics", "calculus": "mathematics",
        "programming": "python-programming", "coding": "python-programming",
        "ai": "artificial-intelligence", "ml": "machine-learning",
        "networking": "computer-networks", "sql": "technical-skills",
    }
    slug = aliases.get(normalized)
    return ReelCategory.query.filter_by(slug=slug).first() if slug else None


def _get_auto_creator() -> CreatorProfile:
    email = "smartstudy-auto-reels@smartstudy-ai.local"
    user = User.query.filter_by(email=email).first()
    if not user:
        username = "smartstudy_ai_feed"
        suffix = 1
        while User.query.filter_by(username=username).first():
            username = f"smartstudy_ai_feed_{suffix}"
            suffix += 1
        user = User(
            full_name="SmartStudy AI",
            username=username,
            email=email,
            password_hash=generate_password_hash(secrets.token_urlsafe(48)),
            role="creator",
            education_level="Educational Feed",
        )
        db.session.add(user)
        db.session.flush()

    profile = CreatorProfile.query.filter_by(user_id=user.id).first()
    if not profile:
        profile = CreatorProfile(
            user_id=user.id,
            display_name="SmartStudy AI",
            headline="Subject-based educational video recommendations",
            bio="Public educational videos selected for SmartStudy learners.",
        )
        db.session.add(profile)
        db.session.flush()
    return profile


def _search_youtube(topic: str, api_key: str) -> list[dict]:
    query = urlencode({
        "part": "snippet",
        "type": "video",
        "videoDuration": "short",
        "videoEmbeddable": "true",
        "safeSearch": "strict",
        "order": "relevance",
        "maxResults": _AUTO_VIDEO_LIMIT_PER_SUBJECT,
        "q": f"{topic} educational lesson",
        "key": api_key,
    })
    request = Request(
        f"https://www.googleapis.com/youtube/v3/search?{query}",
        headers={"Accept": "application/json", "User-Agent": "SmartStudyAI/1.0"},
    )
    with urlopen(request, timeout=3) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload.get("items", [])


def ensure_auto_youtube_reels(topics: list[str]) -> int:
    """Seed a small, subject-matched YouTube library when a feed has no content."""
    api_key = (current_app.config.get("YOUTUBE_API_KEY") or "").strip()
    if not api_key:
        return 0

    categories: list[tuple[ReelCategory, str]] = []
    seen_category_ids = set()
    for topic in topics[:1]:
        category = _category_for_topic(topic)
        if category and category.id not in seen_category_ids:
            categories.append((category, topic))
            seen_category_ids.add(category.id)

    if not categories and not topics:
        for category in ReelCategory.query.order_by(ReelCategory.id.asc()).limit(1).all():
            categories.append((category, category.name))
    if not categories:
        return 0

    added_count = 0
    for category, search_topic in categories:
        cached_count = Reel.query.filter(
            Reel.category_id == category.id,
            Reel.video_url.like("https://www.youtube.com/embed/%"),
        ).count()
        if cached_count > 0:
            continue

        now = time.monotonic()
        if _SEARCH_COOLDOWN_UNTIL.get(category.id, 0) > now:
            continue
        _SEARCH_COOLDOWN_UNTIL[category.id] = now + 1800

        try:
            items = _search_youtube(search_topic, api_key)
            creator = _get_auto_creator() if items else None
            for item in items:
                video_id = (item.get("id") or {}).get("videoId", "")
                snippet = item.get("snippet") or {}
                if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
                    continue

                video_url = f"https://www.youtube.com/embed/{video_id}"
                if Reel.query.filter_by(video_url=video_url).first():
                    continue

                thumbnails = snippet.get("thumbnails") or {}
                thumbnail = (thumbnails.get("high") or thumbnails.get("medium") or {}).get("url", "")
                title = (snippet.get("title") or f"{category.name} study video").strip()[:200]
                description = (snippet.get("description") or "").strip()
                channel = (snippet.get("channelTitle") or "YouTube educator").strip()
                description = f"{description}\nSource: {channel}".strip()[:4000]
                hashtags = f"#{category.slug.replace('-', '')} #YouTube #Study"
                db.session.add(Reel(
                    creator_id=creator.id,
                    category_id=category.id,
                    title=title,
                    description=description,
                    hashtags=hashtags[:255],
                    video_url=video_url,
                    thumbnail_url=thumbnail[:500],
                    duration_seconds=60,
                    difficulty="Beginner",
                    language="English",
                    is_published=True,
                ))
                added_count += 1
            if items:
                db.session.commit()
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            db.session.rollback()
            current_app.logger.warning("Automatic YouTube reel discovery failed for %s: %s", category.slug, exc)
        except Exception:
            db.session.rollback()
            current_app.logger.exception("Could not save automatic YouTube reels for %s.", category.slug)

    return added_count
