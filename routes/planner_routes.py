from datetime import date, datetime, timezone
from flask import Blueprint, g, jsonify, request
from backend.auth import login_required
from backend.database import db
from backend.planner_service import (
    create_personalized_study_plan,
    get_progress_analytics,
    toggle_task_completion,
)
from models.study_models import RevisionTopic, StudyPlan, StudyTask

planner_bp = Blueprint("planner", __name__, url_prefix="/api")


@planner_bp.route("/planner", methods=["GET"])
@login_required
def list_plans():
    plans = StudyPlan.query.filter_by(user_id=g.user.id).order_by(StudyPlan.created_at.desc()).all()
    return jsonify({"plans": [p.to_dict(include_tasks=True) for p in plans]})


@planner_bp.route("/planner/generate", methods=["POST"])
@login_required
def generate_plan():
    data = request.get_json(silent=True) or {}
    subjects = data.get("subjects") or []
    topics = data.get("topics") or []
    if isinstance(subjects, str):
        subjects = [s.strip() for s in subjects.split(",") if s.strip()]
    if isinstance(topics, str):
        topics = [t.strip() for t in topics.split(",") if t.strip()]

    try:
        plan = create_personalized_study_plan(
            user_id=g.user.id,
            title=data.get("title", ""),
            exam_date_str=data.get("exam_date", ""),
            subjects=subjects,
            topics=topics,
            daily_hours=float(data.get("daily_hours", 2)),
            availability_notes=data.get("availability_notes", ""),
        )
        return jsonify({"message": "Personalized study plan created.", "plan": plan.to_dict(include_tasks=True)}), 201
    except (ValueError, TypeError) as exc:
        return jsonify({"error": str(exc)}), 400


@planner_bp.route("/planner/<int:plan_id>", methods=["DELETE"])
@login_required
def delete_plan(plan_id: int):
    plan = StudyPlan.query.filter_by(id=plan_id, user_id=g.user.id).first()
    if not plan:
        return jsonify({"error": "Study plan not found."}), 404
    db.session.delete(plan)
    db.session.commit()
    return jsonify({"message": "Study plan deleted."})


@planner_bp.route("/planner/tasks", methods=["POST"])
@login_required
def add_task():
    data = request.get_json(silent=True) or {}
    plan_id = data.get("plan_id")
    plan = StudyPlan.query.filter_by(id=plan_id, user_id=g.user.id).first()
    if not plan:
        return jsonify({"error": "Study plan not found."}), 404
    try:
        t_date = date.fromisoformat(data.get("task_date") or date.today().isoformat())
    except ValueError:
        return jsonify({"error": "Invalid task date."}), 400

    task = StudyTask(
        plan_id=plan.id,
        user_id=g.user.id,
        subject=(data.get("subject") or "General")[:120],
        topic=(data.get("topic") or "Study Topic")[:180],
        task_date=t_date,
        time_slot=(data.get("time_slot") or "Flexible")[:60],
        duration_minutes=max(10, min(360, int(data.get("duration_minutes", 45)))),
        task_type=data.get("task_type") if data.get("task_type") in ("study", "revision", "quiz", "practice") else "study",
        goal_description=data.get("goal_description", ""),
    )
    db.session.add(task)
    db.session.commit()
    return jsonify({"message": "Study task added.", "task": task.to_dict()}), 201


@planner_bp.route("/planner/tasks/<int:task_id>", methods=["PUT"])
@login_required
def edit_task(task_id: int):
    task = StudyTask.query.filter_by(id=task_id, user_id=g.user.id).first()
    if not task:
        return jsonify({"error": "Task not found."}), 404
    data = request.get_json(silent=True) or {}
    if "topic" in data and data["topic"].strip():
        task.topic = data["topic"].strip()[:180]
    if "subject" in data and data["subject"].strip():
        task.subject = data["subject"].strip()[:120]
    if "time_slot" in data:
        task.time_slot = (data["time_slot"] or "Flexible")[:60]
    if "task_date" in data:
        try:
            task.task_date = date.fromisoformat(data["task_date"])
        except ValueError:
            return jsonify({"error": "Invalid date format."}), 400
    if "duration_minutes" in data:
        task.duration_minutes = max(10, min(360, int(data["duration_minutes"])))
    if "goal_description" in data:
        task.goal_description = data["goal_description"]
    db.session.commit()
    return jsonify({"message": "Task updated.", "task": task.to_dict()})


@planner_bp.route("/planner/tasks/<int:task_id>/toggle", methods=["PATCH"])
@login_required
def toggle_task(task_id: int):
    data = request.get_json(silent=True) or {}
    is_completed = bool(data.get("is_completed", True))
    task = toggle_task_completion(g.user.id, task_id, is_completed)
    if not task:
        return jsonify({"error": "Task not found."}), 404
    return jsonify({"message": "Task status updated.", "task": task.to_dict()})


# --- SMART REVISION SYSTEM ---
@planner_bp.route("/revisions", methods=["GET"])
@login_required
def list_revisions():
    topics = (
        RevisionTopic.query.filter_by(user_id=g.user.id)
        .order_by(RevisionTopic.status.asc(), RevisionTopic.priority.asc(), RevisionTopic.created_at.desc())
        .all()
    )
    return jsonify({"revisions": [t.to_dict() for t in topics]})


@planner_bp.route("/revisions", methods=["POST"])
@login_required
def add_revision_topic():
    data = request.get_json(silent=True) or {}
    topic = (data.get("topic") or "").strip()
    if not topic:
        return jsonify({"error": "Topic name is required."}), 400
    subject = (data.get("subject") or "General").strip()[:120]
    priority = data.get("priority") if data.get("priority") in ("high", "medium", "low") else "medium"
    rev = RevisionTopic(
        user_id=g.user.id,
        subject=subject,
        topic=topic[:180],
        priority=priority,
        mastery_score=float(data.get("mastery_score", 50.0)),
        source=data.get("source", "manual")[:40],
        status="pending",
        next_revision_date=date.today(),
        notes=(data.get("notes") or "")[:1000],
    )
    db.session.add(rev)
    db.session.commit()
    return jsonify({"message": "Topic saved for revision.", "revision": rev.to_dict()}), 201


@planner_bp.route("/revisions/<int:rev_id>", methods=["PATCH"])
@login_required
def update_revision(rev_id: int):
    rev = RevisionTopic.query.filter_by(id=rev_id, user_id=g.user.id).first()
    if not rev:
        return jsonify({"error": "Revision topic not found."}), 404
    data = request.get_json(silent=True) or {}
    if data.get("status") in ("pending", "in_progress", "completed"):
        rev.status = data["status"]
        if data["status"] == "completed":
            rev.last_revised_at = datetime.now(timezone.utc).replace(tzinfo=None)
            rev.mastery_score = min(100.0, float(rev.mastery_score or 50.0) + 20.0)
    if data.get("priority") in ("high", "medium", "low"):
        rev.priority = data["priority"]
    db.session.commit()
    return jsonify({"message": "Revision updated.", "revision": rev.to_dict()})


@planner_bp.route("/revisions/<int:rev_id>", methods=["DELETE"])
@login_required
def delete_revision(rev_id: int):
    rev = RevisionTopic.query.filter_by(id=rev_id, user_id=g.user.id).first()
    if not rev:
        return jsonify({"error": "Revision topic not found."}), 404
    db.session.delete(rev)
    db.session.commit()
    return jsonify({"message": "Revision topic removed."})


# --- PROGRESS ANALYTICS & DASHBOARD ---
@planner_bp.route("/progress", methods=["GET"])
@login_required
def progress_analytics():
    return jsonify(get_progress_analytics(g.user.id))
