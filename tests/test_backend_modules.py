import io
import json
import os
import sys
from unittest.mock import MagicMock, patch
import fitz
import pytest
from docx import Document
from pptx import Presentation

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from backend.database import db
from config import TestingConfig


class LocalTestConfig(TestingConfig):
    SECRET_KEY = "test-secret-key"
    GEMINI_API_KEY = "test-gemini-key"
    WTF_CSRF_ENABLED = True


@pytest.fixture
def client(tmp_path):
    LocalTestConfig.UPLOAD_ROOT = str(tmp_path / "uploads")
    LocalTestConfig.DOCS_UPLOAD_FOLDER = str(tmp_path / "uploads" / "documents")
    LocalTestConfig.VIDEOS_UPLOAD_FOLDER = str(tmp_path / "uploads" / "videos")
    LocalTestConfig.THUMBNAILS_UPLOAD_FOLDER = str(tmp_path / "uploads" / "thumbnails")
    LocalTestConfig.AVATARS_UPLOAD_FOLDER = str(tmp_path / "uploads" / "avatars")

    app = create_app(LocalTestConfig)
    with app.test_client() as test_client:
        yield test_client, app


def _register_and_login(test_client, username="student1", email="student1@example.com", role="student"):
    resp = test_client.post(
        "/api/auth/register",
        json={
            "full_name": f"User {username}",
            "username": username,
            "email": email,
            "password": "StrongPassword123",
            "role": role,
        },
    )
    assert resp.status_code == 201, resp.get_json()
    data = resp.get_json()
    return data["csrf_token"], data["user"]


def _make_sample_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    raw = doc.tobytes()
    doc.close()
    return raw


def _make_sample_docx_bytes(text: str) -> bytes:
    doc = Document()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_sample_pptx_bytes(text: str) -> bytes:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Lecture Slide 1"
    slide.placeholders[1].text = text
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def test_module1_schema_and_categories(client):
    test_client, app = client
    with app.app_context():
        tables = set(db.metadata.tables.keys())
        expected = {
            "users", "study_materials", "notes", "flashcards", "quizzes",
            "quiz_questions", "quiz_attempts", "study_plans", "study_tasks",
            "revision_topics", "chat_history", "user_progress", "reels",
            "reel_categories", "reel_likes", "reel_saves", "reel_comments",
            "reel_views", "user_interests", "user_search_history",
            "reel_quiz_questions", "reel_quiz_attempts", "creator_profiles",
            "user_follows", "friend_requests", "study_shares",
        }
        assert expected.issubset(tables)

    csrf, _ = _register_and_login(test_client)
    res = test_client.get("/api/reels/categories")
    assert res.status_code == 200
    assert len(res.get_json()["categories"]) == 14


def test_module2_auth_csrf_and_isolation(client):
    test_client, _ = client
    csrf1, user1 = _register_and_login(test_client, "alice", "alice@example.com")

    # CSRF guard blocks mutating requests without token
    no_csrf = test_client.put("/api/auth/profile", json={"bio": "Blocked"})
    assert no_csrf.status_code == 403

    # Valid CSRF updates profile
    ok_prof = test_client.put(
        "/api/auth/profile",
        headers={"X-CSRF-Token": csrf1},
        json={"bio": "Learning AI", "preferred_language": "Hinglish", "daily_learning_goal_mins": 45},
    )
    assert ok_prof.status_code == 200
    assert ok_prof.get_json()["user"]["preferred_language"] == "Hinglish"

    # Forgot + Reset password flow
    fp = test_client.post("/api/auth/forgot-password", json={"email": "alice@example.com"})
    assert fp.status_code == 200
    token = fp.get_json()["dev_reset_token"]
    rp = test_client.post(
        "/api/auth/reset-password",
        json={"email": "alice@example.com", "token": token, "new_password": "NewPassword999"},
    )
    assert rp.status_code == 200

    # Login with new password
    test_client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf1})
    lg = test_client.post("/api/auth/login", json={"identifier": "alice", "password": "NewPassword999"})
    assert lg.status_code == 200


def test_module3_document_uploads_and_privacy(client):
    test_client, _ = client
    csrf1, _ = _register_and_login(test_client, "bob", "bob@example.com")

    # Upload PDF, DOCX, PPTX
    for fname, content in [
        ("notes.pdf", _make_sample_pdf_bytes("Python lists and dictionaries are core data structures.")),
        ("doc.docx", _make_sample_docx_bytes("TCP uses a three-way handshake for reliable transport.")),
        ("slides.pptx", _make_sample_pptx_bytes("Supervised learning uses labeled training data.")),
    ]:
        res = test_client.post(
            "/api/materials/upload",
            headers={"X-CSRF-Token": csrf1},
            data={"file": (io.BytesIO(content), fname), "subject": "CS", "title": fname},
            content_type="multipart/form-data",
        )
        assert res.status_code == 201, res.get_json()
        assert res.get_json()["material"]["word_count"] > 0

    mats = test_client.get("/api/materials").get_json()["materials"]
    assert len(mats) == 3
    first_id = mats[0]["id"]

    # Another user cannot view or delete Bob's material
    test_client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf1})
    csrf2, _ = _register_and_login(test_client, "eve", "eve@example.com")
    assert test_client.get(f"/api/materials/{first_id}").status_code == 404
    assert test_client.delete(f"/api/materials/{first_id}", headers={"X-CSRF-Token": csrf2}).status_code == 404


def test_module4_ai_notes_flashcards_quiz_chatbot(client):
    test_client, _ = client
    csrf, _ = _register_and_login(test_client, "carol", "carol@example.com")

    pdf_bytes = _make_sample_pdf_bytes(
        "Binary Search works on sorted arrays in O(log n) time. "
        "Hash Tables provide average O(1) lookup."
    )
    up = test_client.post(
        "/api/materials/upload",
        headers={"X-CSRF-Token": csrf},
        data={"file": (io.BytesIO(pdf_bytes), "dsa.pdf"), "subject": "Data Structures", "title": "DSA Basics"},
        content_type="multipart/form-data",
    )
    mat_id = up.get_json()["material"]["id"]

    with patch("backend.ai_service._call_gemini") as mock_ai:
        # 1. Notes generation
        mock_ai.return_value = "# DSA Short Notes\n- Binary Search: O(log n) on sorted arrays."
        note_res = test_client.post(
            "/api/notes/generate",
            headers={"X-CSRF-Token": csrf},
            json={"material_id": mat_id, "note_type": "exam_oriented", "language": "English"},
        )
        assert note_res.status_code == 201
        note_id = note_res.get_json()["note"]["id"]

        # Edit and search note
        upd = test_client.put(
            f"/api/notes/{note_id}",
            headers={"X-CSRF-Token": csrf},
            json={"title": "Updated DSA Notes", "content": "Binary search + Hash Tables"},
        )
        assert upd.status_code == 200
        assert len(test_client.get("/api/notes?q=Hash").get_json()["notes"]) == 1

        # 2. Flashcards generation + status update
        mock_ai.return_value = json.dumps([
            {"topic": "Binary Search", "question": "What is the time complexity?", "answer": "O(log n)"},
            {"topic": "Hash Tables", "question": "Average lookup complexity?", "answer": "O(1)"},
        ])
        fc_res = test_client.post(
            "/api/flashcards/generate",
            headers={"X-CSRF-Token": csrf},
            json={"material_id": mat_id, "count": 2},
        )
        assert fc_res.status_code == 201
        card_id = fc_res.get_json()["flashcards"][0]["id"]
        patch_fc = test_client.patch(
            f"/api/flashcards/{card_id}/status",
            headers={"X-CSRF-Token": csrf},
            json={"status": "revision"},
        )
        assert patch_fc.status_code == 200
        assert patch_fc.get_json()["flashcard"]["status"] == "revision"

        # 3. Quiz generation + submission + weak topic detection
        mock_ai.return_value = json.dumps([
            {
                "question_text": "Time complexity of Binary Search?",
                "option_a": "O(log n)", "option_b": "O(n^2)", "option_c": "O(1)", "option_d": "O(n!)",
                "correct_option": "A", "explanation": "Divides search space in half.", "topic": "Binary Search",
            },
            {
                "question_text": "Average Hash Table lookup?",
                "option_a": "O(n)", "option_b": "O(1)", "option_c": "O(n log n)", "option_d": "O(2^n)",
                "correct_option": "B", "explanation": "Direct bucket indexing.", "topic": "Hash Tables",
            },
        ])
        q_res = test_client.post(
            "/api/quizzes/generate",
            headers={"X-CSRF-Token": csrf},
            json={"material_id": mat_id, "difficulty": "Medium", "count": 2},
        )
        assert q_res.status_code == 201
        quiz = q_res.get_json()["quiz"]
        q1_id = str(quiz["questions"][0]["id"])
        q2_id = str(quiz["questions"][1]["id"])

        # Answer q1 right (Binary Search), q2 wrong (Hash Tables -> weak topic)
        sub_res = test_client.post(
            f"/api/quizzes/{quiz['id']}/submit",
            headers={"X-CSRF-Token": csrf},
            json={"answers": {q1_id: "A", q2_id: "A"}, "time_taken_seconds": 45},
        )
        assert sub_res.status_code == 200
        sub_data = sub_res.get_json()
        assert sub_data["attempt"]["score"] == 1
        assert sub_data["weak_topics"][0]["topic"] == "Hash Tables"

        wt = test_client.get("/api/weak-topics").get_json()
        assert wt["has_data"] is True
        assert any(t["topic"] == "Hash Tables" for t in wt["focus_topics"])

        # 4. Grounded Chatbot + Explain in My Language
        mock_ai.return_value = json.dumps({
            "answer": "Binary Search runs in O(log n) as stated in your DSA Basics PDF.",
            "grounded_in_material": True,
            "follow_up_questions": ["When does Binary Search fail?"],
        })
        chat_res = test_client.post(
            "/api/chat/ask",
            headers={"X-CSRF-Token": csrf},
            json={"material_id": mat_id, "message": "What is Binary Search complexity?", "language": "Hinglish"},
        )
        assert chat_res.status_code == 200
        assert chat_res.get_json()["assistant_message"]["grounded_in_material"] is True

        mock_ai.return_value = "**Simple Meaning:** Binary search cuts the list in half each step."
        exp_res = test_client.post(
            "/api/explain",
            headers={"X-CSRF-Token": csrf},
            json={"concept": "Binary Search", "language": "Marathi"},
        )
        assert exp_res.status_code == 200


def test_module5_planner_revisions_and_progress(client):
    test_client, _ = client
    csrf, _ = _register_and_login(test_client, "dan", "dan@example.com")

    from datetime import date, timedelta
    exam_day = (date.today() + timedelta(days=5)).isoformat()

    plan_res = test_client.post(
        "/api/planner/generate",
        headers={"X-CSRF-Token": csrf},
        json={
            "title": "Midterm Prep",
            "exam_date": exam_day,
            "subjects": ["Python", "Networks"],
            "topics": ["Recursion", "TCP/IP"],
            "daily_hours": 2,
            "availability_notes": "Evening 6-8 PM",
        },
    )
    assert plan_res.status_code == 201
    tasks = plan_res.get_json()["plan"]["tasks"]
    assert len(tasks) > 0

    t_id = tasks[0]["id"]
    tog = test_client.patch(
        f"/api/planner/tasks/{t_id}/toggle",
        headers={"X-CSRF-Token": csrf},
        json={"is_completed": True},
    )
    assert tog.status_code == 200
    assert tog.get_json()["task"]["is_completed"] is True

    rev = test_client.post(
        "/api/revisions",
        headers={"X-CSRF-Token": csrf},
        json={"subject": "Networks", "topic": "Subnetting", "priority": "high"},
    )
    assert rev.status_code == 201

    prog = test_client.get("/api/progress").get_json()
    assert prog["summary"]["completed_tasks"] == 1
    assert len(prog["weekly_chart"]) == 7


def test_module6_smartreels_and_recommendations(client):
    test_client, _ = client
    csrf_creator, _ = _register_and_login(test_client, "prof_ai", "prof@example.com", role="creator")

    cats = test_client.get("/api/reels/categories").get_json()["categories"]
    py_cat = next(c for c in cats if c["slug"] == "python-programming")
    sec_cat = next(c for c in cats if c["slug"] == "cybersecurity")

    # Upload 2 reels as creator
    quiz_payload = json.dumps([
        {
            "question_text": "Which keyword defines a function in Python?",
            "option_a": "func", "option_b": "def", "option_c": "fn", "option_d": "lambda",
            "correct_option": "B", "explanation": "def defines functions.",
        }
    ])
    for title, cid in [("Python Decorators in 60s", py_cat["id"]), ("SQL Injection Defense", sec_cat["id"])]:
        r = test_client.post(
            "/api/reels/upload",
            headers={"X-CSRF-Token": csrf_creator},
            data={
                "video": (io.BytesIO(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"), "lesson.mp4"),
                "title": title,
                "category_id": str(cid),
                "description": f"Educational lesson on {title}",
                "hashtags": "#coding #learn",
                "quiz_questions_json": quiz_payload if cid == py_cat["id"] else "[]",
            },
            content_type="multipart/form-data",
        )
        assert r.status_code == 201, r.get_json()

    # Student logs in, searches Cybersecurity, watches & likes Cybersecurity reel
    test_client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_creator})
    csrf_stu, _ = _register_and_login(test_client, "learner", "learner@example.com")

    feed = test_client.get("/api/reels/feed?q=Cybersecurity").get_json()
    assert len(feed["reels"]) == 1
    sec_reel_id = feed["reels"][0]["id"]

    # Like, save, comment, watch
    assert test_client.post(f"/api/reels/{sec_reel_id}/like", headers={"X-CSRF-Token": csrf_stu}).get_json()["liked"] is True
    assert test_client.post(f"/api/reels/{sec_reel_id}/save", headers={"X-CSRF-Token": csrf_stu}).get_json()["saved"] is True
    assert test_client.post(
        f"/api/reels/{sec_reel_id}/comments",
        headers={"X-CSRF-Token": csrf_stu},
        json={"comment_text": "Super clear explanation!"},
    ).status_code == 201
    assert test_client.post(
        f"/api/reels/{sec_reel_id}/view",
        headers={"X-CSRF-Token": csrf_stu},
        json={"watch_duration_seconds": 45, "completed": True},
    ).status_code == 200

    # Mini-quiz on Python reel
    all_reels = test_client.get("/api/reels/feed").get_json()["reels"]
    py_reel = next(r for r in all_reels if r["title"].startswith("Python"))
    q_id = str(py_reel["quiz_questions"][0]["id"])
    mq = test_client.post(
        f"/api/reels/{py_reel['id']}/quiz",
        headers={"X-CSRF-Token": csrf_stu},
        json={"answers": {q_id: "B"}},
    )
    assert mq.status_code == 200
    assert mq.get_json()["score"] == 1

    # Reset recommendations
    rst = test_client.post("/api/interests/reset", headers={"X-CSRF-Token": csrf_stu})
    assert rst.status_code == 200

    # Learn More integration (add_revision + AI explain)
    rev_lm = test_client.post(
        f"/api/reels/{py_reel['id']}/learn-more",
        headers={"X-CSRF-Token": csrf_stu},
        json={"action": "add_revision"},
    )
    assert rev_lm.status_code == 200
    assert rev_lm.get_json()["action"] == "add_revision"


def test_module7_frontend_routes_and_security(client):
    test_client, app = client

    # All 14 HTML pages and core assets must serve cleanly
    pages = [
        "/", "/index.html", "/login.html", "/register.html", "/dashboard.html",
        "/upload.html", "/notes.html", "/flashcards.html", "/quiz.html",
        "/chatbot.html", "/planner.html", "/progress.html", "/reels.html",
        "/profile.html", "/creator.html", "/friends.html", "/css/style.css", "/css/responsive.css",
        "/js/main.js", "/js/reels.js", "/js/friends.js",
    ]
    for path in pages:
        res = test_client.get(path)
        assert res.status_code == 200, f"Failed serving {path}: {res.status_code}"

    # Unauthenticated private endpoints return 401
    assert test_client.get("/api/materials").status_code == 401
    assert test_client.get("/api/progress").status_code == 401

    # Private study documents folder must never be exposed via /uploads/documents/
    assert test_client.get("/uploads/documents/secret.pdf").status_code == 403

    # Missing Gemini API key returns clear 503 error (no fake AI responses)
    csrf, _ = _register_and_login(test_client, "keycheck", "keycheck@example.com")
    app.config["GEMINI_API_KEY"] = ""
    ai_res = test_client.post(
        "/api/explain",
        headers={"X-CSRF-Token": csrf},
        json={"concept": "Recursion", "language": "Simple English"},
    )
    assert ai_res.status_code == 503
    assert "GEMINI_API_KEY" in ai_res.get_json()["error"]


def test_module8_friend_requests_and_study_sharing(client):
    test_client, app = client
    csrf_owner, owner = _register_and_login(
        test_client, "social_creator", "social_creator@example.com", role="creator"
    )

    from backend.auth import hash_password
    from models.user import User

    with app.app_context():
        friend_user = User(
            full_name="User study_friend",
            username="study_friend",
            email="study_friend@example.com",
            password_hash=hash_password("StrongPassword123"),
            role="student",
        )
        db.session.add(friend_user)
        db.session.commit()
        friend_id = friend_user.id

    sent = test_client.post(
        "/api/friends/requests",
        headers={"X-CSRF-Token": csrf_owner},
        json={"username": "study_friend"},
    )
    assert sent.status_code == 201
    assert test_client.get("/api/friends").get_json()["outgoing_requests"][0]["user"]["id"] == friend_id

    test_client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_owner})
    friend_login = test_client.post(
        "/api/auth/login",
        json={"identifier": "study_friend", "password": "StrongPassword123"},
    )
    assert friend_login.status_code == 200
    csrf_friend = friend_login.get_json()["csrf_token"]

    accepted = test_client.patch(
        f"/api/friends/requests/{sent.get_json()['request_id']}",
        headers={"X-CSRF-Token": csrf_friend},
        json={"action": "accept"},
    )
    assert accepted.status_code == 200
    assert test_client.get("/api/friends").get_json()["friends"][0]["id"] == owner["id"]

    from models.reel_models import CreatorProfile, Reel, ReelCategory
    from models.study_models import Note

    with app.app_context():
        profile = CreatorProfile.query.filter_by(user_id=owner["id"]).one()
        category = ReelCategory.query.filter_by(slug="python-programming").one()
        note = Note(
            user_id=owner["id"],
            title="Python Functions",
            note_type="short",
            subject="Python",
            topic="Functions",
            language="English",
            content="Use def to define a Python function.",
        )
        reel = Reel(
            creator_id=profile.id,
            category_id=category.id,
            title="Python Functions Reel",
            description="A short lesson about functions.",
            video_url="https://example.com/python-functions.mp4",
            is_published=True,
        )
        db.session.add_all([note, reel])
        db.session.commit()
        note_id, reel_id = note.id, reel.id

    friend_feed = test_client.get("/api/reels/feed?feed_type=friends").get_json()["reels"]
    assert any(item["id"] == reel_id for item in friend_feed)

    test_client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_friend})
    owner_login = test_client.post(
        "/api/auth/login",
        json={"identifier": "social_creator", "password": "StrongPassword123"},
    )
    assert owner_login.status_code == 200
    csrf_owner = owner_login.get_json()["csrf_token"]

    for item_type, item_id in (("note", note_id), ("reel", reel_id)):
        shared = test_client.post(
            "/api/shares",
            headers={"X-CSRF-Token": csrf_owner},
            json={"recipient_id": friend_id, "item_type": item_type, "item_id": item_id},
        )
        assert shared.status_code == 201, shared.get_json()

    test_client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_owner})
    friend_login = test_client.post(
        "/api/auth/login",
        json={"identifier": "study_friend", "password": "StrongPassword123"},
    )
    csrf_friend = friend_login.get_json()["csrf_token"]
    inbox = test_client.get("/api/shares").get_json()["shares"]
    assert {item["item_type"] for item in inbox} == {"note", "reel"}
    assert any(item["item"].get("content") == "Use def to define a Python function." for item in inbox)

    removed = test_client.delete(
        f"/api/friends/{owner['id']}", headers={"X-CSRF-Token": csrf_friend}
    )
    assert removed.status_code == 200
    assert test_client.get("/api/shares").get_json()["shares"] == []
    assert test_client.get("/api/reels/feed?feed_type=friends").get_json()["reels"] == []
