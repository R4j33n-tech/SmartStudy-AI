from datetime import datetime, date
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

db = SQLAlchemy()


def ensure_mysql_database_exists(app) -> bool:
    """Create the MySQL database automatically if it does not exist yet."""
    uri = app.config.get("SQLALCHEMY_DATABASE_URI", "")
    if not uri.startswith("mysql"):
        return True
    try:
        import pymysql
        from urllib.parse import urlparse, unquote

        parsed = urlparse(uri)
        db_name = parsed.path.lstrip("/")
        if not db_name:
            return False
        conn = pymysql.connect(
            host=parsed.hostname or "localhost",
            port=parsed.port or 3306,
            user=unquote(parsed.username or "root"),
            password=unquote(parsed.password or ""),
            charset="utf8mb4",
            autocommit=True,
        )
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        conn.close()
        return True
    except Exception as exc:
        app.logger.warning("Could not verify/create MySQL database: %s", exc)
        return False


def init_db(app) -> None:
    """Initialize SQLAlchemy and create tables + default educational categories."""
    ensure_mysql_database_exists(app)
    db.init_app(app)
    with app.app_context():
        import models  # noqa: F401
        db.create_all()
        seed_default_categories()


def seed_default_categories() -> None:
    """Seed the 14 required SmartReels educational categories if absent."""
    from models.reel_models import ReelCategory

    categories = [
        ("Python Programming", "python-programming", "Python syntax, libraries, OOP, and scripting", "code-2", "#38bdf8"),
        ("Java Programming", "java-programming", "Core Java, JVM, Spring, and enterprise OOP", "coffee", "#f97316"),
        ("C and C++", "c-and-cpp", "Pointers, memory management, STL, and systems programming", "cpu", "#6366f1"),
        ("Web Development", "web-development", "HTML, CSS, JavaScript, APIs, and full-stack architecture", "globe", "#22d3ee"),
        ("Artificial Intelligence", "artificial-intelligence", "LLMs, prompt engineering, agents, and AI foundations", "sparkles", "#a855f7"),
        ("Machine Learning", "machine-learning", "Supervised/unsupervised learning, neural nets, and evaluation", "brain-circuit", "#ec4899"),
        ("Cybersecurity", "cybersecurity", "Network defense, OWASP, cryptography, and ethical hacking", "shield-check", "#10b981"),
        ("Computer Networks", "computer-networks", "TCP/IP, OSI layers, routing, DNS, and HTTP protocols", "network", "#0ea5e9"),
        ("Data Structures", "data-structures", "Arrays, trees, graphs, dynamic programming, and complexity", "git-branch", "#8b5cf6"),
        ("Mathematics", "mathematics", "Calculus, linear algebra, probability, and discrete math", "sigma", "#f59e0b"),
        ("Science", "science", "Physics, chemistry, biology, and scientific concepts", "atom", "#14b8a6"),
        ("English Communication", "english-communication", "Speaking skills, grammar, vocabulary, and presentations", "message-square", "#60a5fa"),
        ("Technical Skills", "technical-skills", "Git, Linux, Docker, SQL, and developer workflows", "terminal", "#34d399"),
        ("Career Guidance", "career-guidance", "Interviews, resumes, roadmaps, and tech career growth", "compass", "#c084fc"),
    ]
    existing_slugs = {c.slug for c in ReelCategory.query.all()}
    added = False
    for name, slug, desc, icon, color in categories:
        if slug not in existing_slugs:
            db.session.add(
                ReelCategory(
                    name=name,
                    slug=slug,
                    description=desc,
                    icon=icon,
                    color=color,
                )
            )
            added = True
    if added:
        db.session.commit()


def record_daily_progress(user_id: int, **increments) -> None:
    """Increment today's learning metrics for a user and update their study streak."""
    from models.study_models import UserProgress
    from models.user import User

    today = date.today()
    progress = UserProgress.query.filter_by(user_id=user_id, activity_date=today).first()
    if not progress:
        progress = UserProgress(user_id=user_id, activity_date=today)
        db.session.add(progress)

    allowed_fields = {
        "topics_completed",
        "notes_generated",
        "quizzes_completed",
        "flashcards_reviewed",
        "study_minutes",
        "reels_watched",
        "tasks_completed",
    }
    for key, val in increments.items():
        if key in allowed_fields and isinstance(val, int) and val > 0:
            setattr(progress, key, (getattr(progress, key) or 0) + val)

    user = db.session.get(User, user_id)
    if user:
        if user.last_active_date is None:
            user.study_streak = 1
        elif (today - user.last_active_date).days == 1:
            user.study_streak = (user.study_streak or 0) + 1
        elif (today - user.last_active_date).days > 1:
            user.study_streak = 1
        elif user.study_streak == 0:
            user.study_streak = 1
        user.last_active_date = today

    db.session.commit()


def check_db_health() -> tuple[bool, str]:
    """Return database connectivity status."""
    try:
        db.session.execute(text("SELECT 1"))
        return True, "connected"
    except Exception as exc:
        return False, str(exc)
