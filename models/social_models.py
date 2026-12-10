from datetime import datetime, timezone
from backend.database import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class FriendRequest(db.Model):
    __tablename__ = "friend_requests"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    requester_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recipient_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    requester = db.relationship("User", foreign_keys=[requester_id])
    recipient = db.relationship("User", foreign_keys=[recipient_id])

    __table_args__ = (
        db.UniqueConstraint("requester_id", "recipient_id", name="uq_friend_request_pair"),
        db.CheckConstraint("requester_id <> recipient_id", name="ck_friend_request_not_self"),
        db.CheckConstraint("status IN ('pending', 'accepted', 'declined')", name="ck_friend_request_status"),
    )


class StudyShare(db.Model):
    __tablename__ = "study_shares"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recipient_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    item_type = db.Column(db.String(10), nullable=False)
    item_id = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    sender = db.relationship("User", foreign_keys=[sender_id])
    recipient = db.relationship("User", foreign_keys=[recipient_id])

    __table_args__ = (
        db.CheckConstraint("item_type IN ('note', 'reel')", name="ck_study_share_item_type"),
        db.CheckConstraint("sender_id <> recipient_id", name="ck_study_share_not_self"),
        db.UniqueConstraint("sender_id", "recipient_id", "item_type", "item_id", name="uq_study_share_item"),
    )
