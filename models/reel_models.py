from datetime import datetime, timezone
from backend.database import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ReelCategory(db.Model):
    __tablename__ = "reel_categories"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    slug = db.Column(db.String(120), nullable=False, unique=True)
    description = db.Column(db.String(255), nullable=True)
    icon = db.Column(db.String(60), nullable=True)
    color = db.Column(db.String(30), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description or "",
            "icon": self.icon or "book-open",
            "color": self.color or "#22d3ee",
        }


class CreatorProfile(db.Model):
    __tablename__ = "creator_profiles"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True)
    display_name = db.Column(db.String(120), nullable=False)
    headline = db.Column(db.String(200), nullable=True)
    bio = db.Column(db.Text, nullable=True)
    expertise_subjects = db.Column(db.String(255), nullable=True)
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    followers_count = db.Column(db.Integer, nullable=False, default=0)
    total_views = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="creator_profile")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "display_name": self.display_name,
            "username": self.user.username if self.user else "",
            "avatar_url": self.user.avatar_url if self.user else "",
            "headline": self.headline or "Educator",
            "bio": self.bio or "",
            "expertise_subjects": self.expertise_subjects or "",
            "is_verified": self.is_verified,
            "followers_count": self.followers_count,
            "total_views": self.total_views,
        }


class Reel(db.Model):
    __tablename__ = "reels"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    creator_id = db.Column(db.Integer, db.ForeignKey("creator_profiles.id", ondelete="CASCADE"), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("reel_categories.id", ondelete="RESTRICT"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    hashtags = db.Column(db.String(255), nullable=True)
    video_url = db.Column(db.String(500), nullable=False)
    thumbnail_url = db.Column(db.String(500), nullable=True)
    captions_text = db.Column(db.Text, nullable=True)
    duration_seconds = db.Column(db.Integer, nullable=False, default=60)
    difficulty = db.Column(db.String(40), nullable=False, default="Beginner")
    language = db.Column(db.String(40), nullable=False, default="English")
    is_published = db.Column(db.Boolean, nullable=False, default=True)
    views_count = db.Column(db.Integer, nullable=False, default=0)
    likes_count = db.Column(db.Integer, nullable=False, default=0)
    saves_count = db.Column(db.Integer, nullable=False, default=0)
    comments_count = db.Column(db.Integer, nullable=False, default=0)
    reports_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    creator = db.relationship("CreatorProfile", lazy=True)
    category = db.relationship("ReelCategory", lazy=True)
    quiz_questions = db.relationship("ReelQuizQuestion", backref="reel", cascade="all, delete-orphan", lazy=True)

    def to_dict(self, current_user_id: int | None = None) -> dict:
        liked = False
        saved = False
        following = False
        if current_user_id:
            liked = ReelLike.query.filter_by(reel_id=self.id, user_id=current_user_id).first() is not None
            saved = ReelSave.query.filter_by(reel_id=self.id, user_id=current_user_id).first() is not None
            following = UserFollow.query.filter_by(follower_id=current_user_id, creator_id=self.creator_id).first() is not None
        return {
            "id": self.id,
            "creator_id": self.creator_id,
            "creator": self.creator.to_dict() if self.creator else None,
            "category_id": self.category_id,
            "category": self.category.to_dict() if self.category else None,
            "title": self.title,
            "description": self.description or "",
            "hashtags": self.hashtags or "",
            "video_url": self.video_url,
            "thumbnail_url": self.thumbnail_url or "",
            "captions_text": self.captions_text or "",
            "duration_seconds": self.duration_seconds,
            "difficulty": self.difficulty,
            "language": self.language,
            "is_published": self.is_published,
            "views_count": self.views_count,
            "likes_count": self.likes_count,
            "saves_count": self.saves_count,
            "comments_count": self.comments_count,
            "liked": liked,
            "saved": saved,
            "following_creator": following,
            "has_quiz": len(self.quiz_questions) > 0,
            "quiz_questions": [q.to_dict() for q in self.quiz_questions],
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ReelLike(db.Model):
    __tablename__ = "reel_likes"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    reel_id = db.Column(db.Integer, db.ForeignKey("reels.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (db.UniqueConstraint("reel_id", "user_id", name="uq_reel_like"),)


class ReelSave(db.Model):
    __tablename__ = "reel_saves"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    reel_id = db.Column(db.Integer, db.ForeignKey("reels.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (db.UniqueConstraint("reel_id", "user_id", name="uq_reel_save"),)


class ReelComment(db.Model):
    __tablename__ = "reel_comments"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    reel_id = db.Column(db.Integer, db.ForeignKey("reels.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    comment_text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", lazy=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "reel_id": self.reel_id,
            "user_id": self.user_id,
            "username": self.user.username if self.user else "student",
            "full_name": self.user.full_name if self.user else "Student",
            "comment_text": self.comment_text,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ReelView(db.Model):
    __tablename__ = "reel_views"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    reel_id = db.Column(db.Integer, db.ForeignKey("reels.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    watch_duration_seconds = db.Column(db.Integer, nullable=False, default=0)
    completed = db.Column(db.Boolean, nullable=False, default=False)
    not_interested = db.Column(db.Boolean, nullable=False, default=False)
    viewed_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class UserInterest(db.Model):
    __tablename__ = "user_interests"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("reel_categories.id", ondelete="SET NULL"), nullable=True)
    topic_keyword = db.Column(db.String(120), nullable=False)
    interest_score = db.Column(db.Numeric(6, 2), nullable=False, default=1.0)
    source = db.Column(db.String(40), nullable=False, default="selected")
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    category = db.relationship("ReelCategory", lazy=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "category_id": self.category_id,
            "category_name": self.category.name if self.category else None,
            "topic_keyword": self.topic_keyword,
            "interest_score": float(self.interest_score or 0),
            "source": self.source,
        }


class UserSearchHistory(db.Model):
    __tablename__ = "user_search_history"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    query_text = db.Column(db.String(255), nullable=False)
    category_name = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class ReelQuizQuestion(db.Model):
    __tablename__ = "reel_quiz_questions"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    reel_id = db.Column(db.Integer, db.ForeignKey("reels.id", ondelete="CASCADE"), nullable=False, index=True)
    question_text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(400), nullable=False)
    option_b = db.Column(db.String(400), nullable=False)
    option_c = db.Column(db.String(400), nullable=False)
    option_d = db.Column(db.String(400), nullable=False)
    correct_option = db.Column(db.String(1), nullable=False)
    explanation = db.Column(db.Text, nullable=True)

    def to_dict(self, include_answer: bool = False) -> dict:
        data = {
            "id": self.id,
            "reel_id": self.reel_id,
            "question_text": self.question_text,
            "options": {
                "A": self.option_a,
                "B": self.option_b,
                "C": self.option_c,
                "D": self.option_d,
            },
        }
        if include_answer:
            data["correct_option"] = self.correct_option
            data["explanation"] = self.explanation or ""
        return data


class ReelQuizAttempt(db.Model):
    __tablename__ = "reel_quiz_attempts"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    reel_id = db.Column(db.Integer, db.ForeignKey("reels.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    score = db.Column(db.Integer, nullable=False, default=0)
    total_questions = db.Column(db.Integer, nullable=False, default=0)
    answers_json = db.Column(db.JSON, nullable=True)
    attempted_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class UserFollow(db.Model):
    __tablename__ = "user_follows"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    follower_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    creator_id = db.Column(db.Integer, db.ForeignKey("creator_profiles.id", ondelete="CASCADE"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (db.UniqueConstraint("follower_id", "creator_id", name="uq_user_follow"),)
