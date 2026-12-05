from datetime import datetime, timezone
from backend.database import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    full_name = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(60), nullable=False, unique=True, index=True)
    email = db.Column(db.String(180), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum("student", "creator", "admin", name="user_role"), nullable=False, default="student")
    bio = db.Column(db.Text, nullable=True)
    education_level = db.Column(db.String(80), nullable=True)
    preferred_language = db.Column(db.String(40), nullable=False, default="English")
    daily_learning_goal_mins = db.Column(db.Integer, nullable=False, default=30)
    avatar_url = db.Column(db.String(255), nullable=True)
    study_streak = db.Column(db.Integer, nullable=False, default=0)
    last_active_date = db.Column(db.Date, nullable=True)
    reset_token = db.Column(db.String(128), nullable=True)
    reset_token_expires_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    creator_profile = db.relationship("CreatorProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")

    def to_dict(self, include_private: bool = True) -> dict:
        data = {
            "id": self.id,
            "full_name": self.full_name,
            "username": self.username,
            "role": self.role,
            "bio": self.bio or "",
            "education_level": self.education_level or "",
            "preferred_language": self.preferred_language,
            "daily_learning_goal_mins": self.daily_learning_goal_mins,
            "avatar_url": self.avatar_url or "",
            "study_streak": self.study_streak,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_private:
            data["email"] = self.email
            data["last_active_date"] = self.last_active_date.isoformat() if self.last_active_date else None
            data["has_creator_profile"] = self.creator_profile is not None
        return data
