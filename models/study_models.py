from datetime import datetime, timezone
from backend.database import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class StudyMaterial(db.Model):
    __tablename__ = "study_materials"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_type = db.Column(db.String(20), nullable=False)
    file_size = db.Column(db.BigInteger, nullable=False, default=0)
    subject = db.Column(db.String(120), nullable=True, index=True)
    extracted_text = db.Column(db.Text().with_variant(db.Text(length=4294967295), "mysql"), nullable=True)
    word_count = db.Column(db.Integer, nullable=False, default=0)
    page_count = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(40), nullable=False, default="processed")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self, include_text: bool = False) -> dict:
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "original_filename": self.original_filename,
            "file_type": self.file_type,
            "file_size": self.file_size,
            "subject": self.subject or "General",
            "word_count": self.word_count,
            "page_count": self.page_count,
            "status": self.status,
            "preview_text": (self.extracted_text or "")[:400],
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_text:
            data["extracted_text"] = self.extracted_text or ""
        return data


class Note(db.Model):
    __tablename__ = "notes"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    material_id = db.Column(db.Integer, db.ForeignKey("study_materials.id", ondelete="SET NULL"), nullable=True)
    title = db.Column(db.String(255), nullable=False)
    note_type = db.Column(db.String(50), nullable=False, default="short", index=True)
    subject = db.Column(db.String(120), nullable=True)
    topic = db.Column(db.String(180), nullable=True)
    language = db.Column(db.String(40), nullable=False, default="English")
    content = db.Column(db.Text().with_variant(db.Text(length=4294967295), "mysql"), nullable=False)
    is_saved = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "material_id": self.material_id,
            "title": self.title,
            "note_type": self.note_type,
            "subject": self.subject or "General",
            "topic": self.topic or "",
            "language": self.language,
            "content": self.content,
            "is_saved": self.is_saved,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Flashcard(db.Model):
    __tablename__ = "flashcards"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    material_id = db.Column(db.Integer, db.ForeignKey("study_materials.id", ondelete="SET NULL"), nullable=True)
    subject = db.Column(db.String(120), nullable=True)
    topic = db.Column(db.String(180), nullable=False, default="General", index=True)
    question = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, nullable=False)
    status = db.Column(db.Enum("new", "understood", "revision", name="flashcard_status"), nullable=False, default="new")
    review_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "material_id": self.material_id,
            "subject": self.subject or "General",
            "topic": self.topic,
            "question": self.question,
            "answer": self.answer,
            "status": self.status,
            "review_count": self.review_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Quiz(db.Model):
    __tablename__ = "quizzes"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    material_id = db.Column(db.Integer, db.ForeignKey("study_materials.id", ondelete="SET NULL"), nullable=True)
    title = db.Column(db.String(255), nullable=False)
    subject = db.Column(db.String(120), nullable=True)
    topic = db.Column(db.String(180), nullable=True)
    difficulty = db.Column(db.Enum("Easy", "Medium", "Hard", name="quiz_difficulty"), nullable=False, default="Medium")
    time_limit_seconds = db.Column(db.Integer, nullable=False, default=600)
    question_count = db.Column(db.Integer, nullable=False, default=5)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    questions = db.relationship("QuizQuestion", backref="quiz", cascade="all, delete-orphan", lazy=True)

    def to_dict(self, include_questions: bool = False, include_answers: bool = False) -> dict:
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "material_id": self.material_id,
            "title": self.title,
            "subject": self.subject or "General",
            "topic": self.topic or "",
            "difficulty": self.difficulty,
            "time_limit_seconds": self.time_limit_seconds,
            "question_count": self.question_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_questions:
            data["questions"] = [q.to_dict(include_answer=include_answers) for q in self.questions]
        return data


class QuizQuestion(db.Model):
    __tablename__ = "quiz_questions"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False, index=True)
    question_text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(500), nullable=False)
    option_b = db.Column(db.String(500), nullable=False)
    option_c = db.Column(db.String(500), nullable=False)
    option_d = db.Column(db.String(500), nullable=False)
    correct_option = db.Column(db.String(1), nullable=False)
    explanation = db.Column(db.Text, nullable=True)
    topic = db.Column(db.String(180), nullable=True)

    def to_dict(self, include_answer: bool = False) -> dict:
        data = {
            "id": self.id,
            "quiz_id": self.quiz_id,
            "question_text": self.question_text,
            "options": {
                "A": self.option_a,
                "B": self.option_b,
                "C": self.option_c,
                "D": self.option_d,
            },
            "topic": self.topic or "General",
        }
        if include_answer:
            data["correct_option"] = self.correct_option
            data["explanation"] = self.explanation or ""
        return data


class QuizAttempt(db.Model):
    __tablename__ = "quiz_attempts"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    score = db.Column(db.Integer, nullable=False, default=0)
    total_questions = db.Column(db.Integer, nullable=False, default=0)
    percentage = db.Column(db.Numeric(5, 2), nullable=False, default=0.0)
    time_taken_seconds = db.Column(db.Integer, nullable=False, default=0)
    answers_json = db.Column(db.JSON, nullable=True)
    weak_topics_json = db.Column(db.JSON, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    quiz = db.relationship("Quiz", lazy=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "quiz_id": self.quiz_id,
            "quiz_title": self.quiz.title if self.quiz else "",
            "subject": self.quiz.subject if self.quiz else "General",
            "difficulty": self.quiz.difficulty if self.quiz else "Medium",
            "score": self.score,
            "total_questions": self.total_questions,
            "percentage": float(self.percentage or 0),
            "time_taken_seconds": self.time_taken_seconds,
            "answers": self.answers_json or [],
            "weak_topics": self.weak_topics_json or [],
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class StudyPlan(db.Model):
    __tablename__ = "study_plans"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    exam_date = db.Column(db.Date, nullable=False)
    subjects_json = db.Column(db.JSON, nullable=False)
    topics_json = db.Column(db.JSON, nullable=False)
    daily_hours = db.Column(db.Numeric(4, 2), nullable=False, default=2.0)
    availability_notes = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    tasks = db.relationship("StudyTask", backref="plan", cascade="all, delete-orphan", order_by="StudyTask.task_date", lazy=True)

    def to_dict(self, include_tasks: bool = True) -> dict:
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "exam_date": self.exam_date.isoformat() if self.exam_date else None,
            "subjects": self.subjects_json or [],
            "topics": self.topics_json or [],
            "daily_hours": float(self.daily_hours or 0),
            "availability_notes": self.availability_notes or "",
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_tasks:
            data["tasks"] = [t.to_dict() for t in self.tasks]
        return data


class StudyTask(db.Model):
    __tablename__ = "study_tasks"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    plan_id = db.Column(db.Integer, db.ForeignKey("study_plans.id", ondelete="CASCADE"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject = db.Column(db.String(120), nullable=False)
    topic = db.Column(db.String(180), nullable=False)
    task_date = db.Column(db.Date, nullable=False, index=True)
    time_slot = db.Column(db.String(60), nullable=True)
    duration_minutes = db.Column(db.Integer, nullable=False, default=45)
    task_type = db.Column(db.Enum("study", "revision", "quiz", "practice", name="task_type"), nullable=False, default="study")
    goal_description = db.Column(db.Text, nullable=True)
    is_completed = db.Column(db.Boolean, nullable=False, default=False)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "plan_id": self.plan_id,
            "subject": self.subject,
            "topic": self.topic,
            "task_date": self.task_date.isoformat() if self.task_date else None,
            "time_slot": self.time_slot or "Flexible",
            "duration_minutes": self.duration_minutes,
            "task_type": self.task_type,
            "goal_description": self.goal_description or "",
            "is_completed": self.is_completed,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class RevisionTopic(db.Model):
    __tablename__ = "revision_topics"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject = db.Column(db.String(120), nullable=False)
    topic = db.Column(db.String(180), nullable=False)
    priority = db.Column(db.Enum("high", "medium", "low", name="revision_priority"), nullable=False, default="medium")
    mastery_score = db.Column(db.Numeric(5, 2), nullable=False, default=50.0)
    source = db.Column(db.String(40), nullable=False, default="manual")
    status = db.Column(db.Enum("pending", "in_progress", "completed", name="revision_status"), nullable=False, default="pending")
    next_revision_date = db.Column(db.Date, nullable=True)
    last_revised_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "subject": self.subject,
            "topic": self.topic,
            "priority": self.priority,
            "mastery_score": float(self.mastery_score or 0),
            "source": self.source,
            "status": self.status,
            "next_revision_date": self.next_revision_date.isoformat() if self.next_revision_date else None,
            "last_revised_at": self.last_revised_at.isoformat() if self.last_revised_at else None,
            "notes": self.notes or "",
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ChatHistory(db.Model):
    __tablename__ = "chat_history"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    material_id = db.Column(db.Integer, db.ForeignKey("study_materials.id", ondelete="SET NULL"), nullable=True)
    session_id = db.Column(db.String(64), nullable=False, default="default", index=True)
    role = db.Column(db.Enum("user", "assistant", name="chat_role"), nullable=False)
    language = db.Column(db.String(40), nullable=False, default="English")
    message = db.Column(db.Text().with_variant(db.Text(length=4294967295), "mysql"), nullable=False)
    grounded_in_material = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "material_id": self.material_id,
            "session_id": self.session_id,
            "role": self.role,
            "language": self.language,
            "message": self.message,
            "grounded_in_material": self.grounded_in_material,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class UserProgress(db.Model):
    __tablename__ = "user_progress"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    activity_date = db.Column(db.Date, nullable=False)
    topics_completed = db.Column(db.Integer, nullable=False, default=0)
    notes_generated = db.Column(db.Integer, nullable=False, default=0)
    quizzes_completed = db.Column(db.Integer, nullable=False, default=0)
    flashcards_reviewed = db.Column(db.Integer, nullable=False, default=0)
    study_minutes = db.Column(db.Integer, nullable=False, default=0)
    reels_watched = db.Column(db.Integer, nullable=False, default=0)
    tasks_completed = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (db.UniqueConstraint("user_id", "activity_date", name="uq_user_progress_day"),)

    def to_dict(self) -> dict:
        return {
            "activity_date": self.activity_date.isoformat(),
            "topics_completed": self.topics_completed,
            "notes_generated": self.notes_generated,
            "quizzes_completed": self.quizzes_completed,
            "flashcards_reviewed": self.flashcards_reviewed,
            "study_minutes": self.study_minutes,
            "reels_watched": self.reels_watched,
            "tasks_completed": self.tasks_completed,
        }
