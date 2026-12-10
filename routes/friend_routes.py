from datetime import datetime, timezone
from sqlalchemy import and_, or_
from flask import Blueprint, g, jsonify, request

from backend.auth import login_required
from backend.database import db
from models.reel_models import Reel
from models.social_models import FriendRequest, StudyShare
from models.study_models import Note
from models.user import User


friends_bp = Blueprint("friends", __name__, url_prefix="/api")


def _friendship_filter(user_id: int, other_id: int):
    return or_(
        and_(FriendRequest.requester_id == user_id, FriendRequest.recipient_id == other_id),
        and_(FriendRequest.requester_id == other_id, FriendRequest.recipient_id == user_id),
    )


def _user_summary(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "full_name": user.full_name,
        "avatar_url": user.avatar_url or "",
    }


def _request_summary(row: FriendRequest, incoming: bool) -> dict:
    other = row.requester if incoming else row.recipient
    return {
        "id": row.id,
        "status": row.status,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "user": _user_summary(other),
    }


def are_friends(first_id: int, second_id: int) -> bool:
    return FriendRequest.query.filter(
        FriendRequest.status == "accepted",
        _friendship_filter(first_id, second_id),
    ).first() is not None


@friends_bp.route("/friends", methods=["GET"])
@login_required
def list_friends():
    user_id = g.user.id
    incoming = FriendRequest.query.filter_by(recipient_id=user_id, status="pending").order_by(FriendRequest.created_at.desc()).all()
    outgoing = FriendRequest.query.filter_by(requester_id=user_id, status="pending").order_by(FriendRequest.created_at.desc()).all()
    accepted = FriendRequest.query.filter(
        FriendRequest.status == "accepted",
        or_(FriendRequest.requester_id == user_id, FriendRequest.recipient_id == user_id),
    ).order_by(FriendRequest.updated_at.desc()).all()
    friends = []
    for row in accepted:
        other = row.recipient if row.requester_id == user_id else row.requester
        if other:
            friends.append(_user_summary(other))

    return jsonify({
        "friends": friends,
        "incoming_requests": [_request_summary(row, True) for row in incoming],
        "outgoing_requests": [_request_summary(row, False) for row in outgoing],
    })


@friends_bp.route("/friends/requests", methods=["POST"])
@login_required
def send_friend_request():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    if not username:
        return jsonify({"error": "Enter the student's username."}), 400

    target = User.query.filter(User.username.ilike(username)).first()
    if not target:
        return jsonify({"error": "No student found with that username."}), 404
    if target.id == g.user.id:
        return jsonify({"error": "You cannot send a friend request to yourself."}), 400

    rows = FriendRequest.query.filter(_friendship_filter(g.user.id, target.id)).all()
    if any(row.status == "accepted" for row in rows):
        return jsonify({"error": "You are already friends."}), 409
    pending = next((row for row in rows if row.status == "pending"), None)
    if pending:
        if pending.requester_id == g.user.id:
            return jsonify({"error": "A friend request is already pending."}), 409
        return jsonify({"error": "This student already sent you a request. Accept it below."}), 409

    same_direction = next((row for row in rows if row.requester_id == g.user.id), None)
    if same_direction:
        same_direction.status = "pending"
        same_direction.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        row = same_direction
    else:
        row = FriendRequest(requester_id=g.user.id, recipient_id=target.id, status="pending")
        db.session.add(row)
    db.session.commit()
    return jsonify({"message": f"Friend request sent to @{target.username}.", "request_id": row.id}), 201


@friends_bp.route("/friends/requests/<int:request_id>", methods=["PATCH"])
@login_required
def update_friend_request(request_id: int):
    row = db.session.get(FriendRequest, request_id)
    if not row:
        return jsonify({"error": "Friend request not found."}), 404
    action = ((request.get_json(silent=True) or {}).get("action") or "").strip().lower()
    if row.status != "pending":
        return jsonify({"error": "This friend request is no longer pending."}), 409

    if action in ("accept", "decline"):
        if row.recipient_id != g.user.id:
            return jsonify({"error": "Only the recipient can accept or decline this request."}), 403
        row.status = "accepted" if action == "accept" else "declined"
    elif action == "cancel":
        if row.requester_id != g.user.id:
            return jsonify({"error": "Only the sender can cancel this request."}), 403
        db.session.delete(row)
    else:
        return jsonify({"error": "Choose accept, decline, or cancel."}), 400

    db.session.commit()
    return jsonify({"message": "Friend request updated."})


@friends_bp.route("/friends/<int:friend_id>", methods=["DELETE"])
@login_required
def remove_friend(friend_id: int):
    if friend_id == g.user.id:
        return jsonify({"error": "Invalid friend."}), 400
    rows = FriendRequest.query.filter(
        FriendRequest.status == "accepted",
        _friendship_filter(g.user.id, friend_id),
    ).all()
    if not rows:
        return jsonify({"error": "Friend not found."}), 404
    for row in rows:
        db.session.delete(row)
    db.session.commit()
    return jsonify({"message": "Friend removed."})


@friends_bp.route("/shares", methods=["GET"])
@login_required
def list_shared_items():
    rows = StudyShare.query.filter_by(recipient_id=g.user.id).order_by(StudyShare.created_at.desc()).limit(100).all()
    shared = []
    for row in rows:
        # A share is only readable while the sender and recipient are friends.
        if not are_friends(row.sender_id, row.recipient_id):
            continue
        item = None
        if row.item_type == "note":
            note = db.session.get(Note, row.item_id)
            if note:
                item = {
                    "id": note.id,
                    "title": note.title,
                    "subject": note.subject or "General",
                    "content": note.content,
                    "language": note.language,
                }
        elif row.item_type == "reel":
            reel = db.session.get(Reel, row.item_id)
            if reel and reel.is_published:
                item = reel.to_dict(current_user_id=g.user.id)
        if item:
            shared.append({
                "id": row.id,
                "item_type": row.item_type,
                "created_at": row.created_at.isoformat() if row.created_at else None,
                "sender": _user_summary(row.sender),
                "item": item,
            })
    return jsonify({"shares": shared})


@friends_bp.route("/shares", methods=["POST"])
@login_required
def share_study_item():
    data = request.get_json(silent=True) or {}
    try:
        recipient_id = int(data.get("recipient_id"))
        item_id = int(data.get("item_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "Choose a friend and a valid item."}), 400
    item_type = (data.get("item_type") or "").strip().lower()
    if recipient_id == g.user.id or item_type not in ("note", "reel") or item_id < 1:
        return jsonify({"error": "Choose a valid friend, note, or reel to share."}), 400
    if not User.query.filter_by(id=recipient_id).first():
        return jsonify({"error": "Friend not found."}), 404
    if not are_friends(g.user.id, recipient_id):
        return jsonify({"error": "You can share study items with accepted friends only."}), 403

    if item_type == "note":
        item = Note.query.filter_by(id=item_id, user_id=g.user.id).first()
        if not item:
            return jsonify({"error": "That note was not found in your account."}), 404
    else:
        item = db.session.get(Reel, item_id)
        if not item or not item.is_published:
            return jsonify({"error": "Only published reels can be shared."}), 404

    duplicate = StudyShare.query.filter_by(
        sender_id=g.user.id,
        recipient_id=recipient_id,
        item_type=item_type,
        item_id=item_id,
    ).first()
    if duplicate:
        return jsonify({"error": "You have already shared this item with that friend."}), 409

    share = StudyShare(
        sender_id=g.user.id,
        recipient_id=recipient_id,
        item_type=item_type,
        item_id=item_id,
    )
    db.session.add(share)
    db.session.commit()
    return jsonify({"message": "Study item shared with your friend.", "share_id": share.id}), 201
