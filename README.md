# SmartStudy AI — Learn Smarter, Not Harder

SmartStudy AI is a full-stack AI-powered personalized learning and educational short-video platform built with **Flask**, **MySQL**, **SQLAlchemy**, **Google Gemini AI**, **Chart.js**, and responsive **HTML5/CSS3/JavaScript**.

---

## Core Modules & Features

1. **User Authentication & Security**
   - Registration, login, logout, forgot/reset password, profile editing, avatar upload, password change
   - `pbkdf2:sha256` password hashing, `HttpOnly` sessions, CSRF token validation, rate limiting, and per-user private data isolation
2. **AI Study Material Upload & Reader**
   - Drag-and-drop upload for `PDF` (PyMuPDF), `PPT/PPTX` (python-pptx), and `DOC/DOCX` (python-docx)
   - File validation, upload progress bar, text extraction, preview, and secure private storage
3. **AI Smart Notes Generator**
   - 7 note modes: Short, Detailed, Important Points, Definitions, Examples, Topic-Wise, Exam-Oriented
   - Edit, search, copy, and download notes in Markdown
4. **AI Flashcards**
   - Interactive 3D flip cards, Next/Previous, Understood vs Revision status tracking, topic filtering
5. **AI Quiz Generator & Weak Topic Detector**
   - Easy / Medium / Hard MCQs with timer, explanations, attempt history, retake flow, and encouraging Weak Topic analysis
6. **Smart AI Chatbot & Explain in My Language**
   - Prioritizes uploaded study material and clearly states when an answer is not found in the document
   - Supports **English**, **Simple English**, **Hindi**, **Hinglish**, and **Marathi**
7. **Personalized Study Planner & Smart Revision**
   - Generates daily study schedules from exam date, subjects, topics, and availability, prioritizing weak topics
   - Task editing, completion tracking, and Smart Revision queue
8. **Learning Progress & Analytics**
   - Interactive Chart.js charts for weekly study minutes, quiz score progression, subject mastery, and study streaks
9. **SmartReels – Learn While You Scroll**
   - Vertical educational reel feed across 14 STEM & career categories
   - Subject-based discovery of public, embeddable YouTube videos when a feed has no creator uploads (requires optional `YOUTUBE_API_KEY`)
   - Multi-signal AI recommendation engine (search history, watch duration, completion, saves, likes, selected interests, mini quiz performance)
   - Likes, saves, comments, creator follow, captions, playback speed, mute/unmute, report, Not Interested, interest reset, **Learn More** AI bridge, **Mini Quizzes**, and **Creator Studio**
10. **Study Friends & Sharing**
   - Send, accept, decline, or cancel friend requests by username
   - Browse published reels uploaded by accepted friends and privately share saved notes or published reels
   - Shared notes and reels are visible only while sender and recipient remain friends

---

## Project Structure

```text
SmartStudy-AI/
├── app.py
├── config.py
├── requirements.txt
├── .env.example
├── README.md
├── backend/
│   ├── ai_service.py
│   ├── auth.py
│   ├── database.py
│   ├── document_reader.py
│   ├── notes_service.py
│   ├── planner_service.py
│   ├── quiz_service.py
│   ├── recommendation_service.py
│   └── reels_service.py
├── models/
│   ├── __init__.py
│   ├── user.py
│   ├── study_models.py
│   ├── reel_models.py
│   └── social_models.py
├── routes/
│   ├── __init__.py
│   ├── auth_routes.py
│   ├── upload_routes.py
│   ├── study_routes.py
│   ├── planner_routes.py
│   ├── reels_routes.py
│   └── friend_routes.py
├── database/
│   └── schema.sql
├── frontend/
│   ├── index.html, login.html, register.html, dashboard.html,
│   │   upload.html, notes.html, flashcards.html, quiz.html,
│   │   chatbot.html, planner.html, progress.html, reels.html,
│   │   profile.html, creator.html, friends.html
│   ├── css/ (style.css, responsive.css)
│   └── js/  (main.js, auth.js, dashboard.js, upload.js, notes.js,
│             flashcards.js, quiz.js, chatbot.js, planner.js,
│             progress.js, reels.js, creator.js, profile.js, friends.js)
├── uploads/
└── tests/
    └── test_backend_modules.py
```

---

## Installation & Setup

### 1. Create Virtual Environment & Install Dependencies
```powershell
cd SmartStudy-AI
py -3.14 -m venv .venv314
.venv314\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables (`.env`)
Copy `.env.example` to `.env` and set your credentials:
```powershell
copy .env.example .env
```
Edit `.env`:
- `SECRET_KEY`: Strong random secret key
- `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE=smartstudy_ai`
- `GEMINI_API_KEY`: Your Google Gemini API key from Google AI Studio
- `YOUTUBE_API_KEY`: Optional Google Cloud API key with YouTube Data API v3 enabled. SmartReels uses it to find public, embeddable short videos for subjects when the selected feed has no uploaded reels. Keep it in deployment environment variables, never in Git.
- For production password-reset emails, configure `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, and `MAIL_FROM`. Use `MAIL_USE_TLS=true` for STARTTLS (usually port 587), or `MAIL_USE_SSL=true` for implicit TLS (usually port 465). Store these only as deployment environment variables, never in Git.

In local development (`FLASK_ENV=development`), the password reset code is shown in the reset dialog. In production, configure the SMTP variables above so reset codes reach the registered email address.

### 3. MySQL Database Setup
Ensure MySQL 8.0+ is running (`MySQL80` service on Windows).
Option A (Automatic): `app.py` automatically creates the `smartstudy_ai` database, all 26 tables, and seeds the 14 `reel_categories` on startup once valid `MYSQL_*` credentials are configured in `.env`.
Option B (Manual SQL):
```powershell
mysql -u root -p < database/schema.sql
```

### 4. Run the Application
Double-click `START.bat` (or run from PowerShell):
```powershell
.\START.bat
```
To stop the server:
```powershell
.\STOP.bat
```
Or run manually:
```powershell
.venv314\Scripts\python.exe app.py
```
Open `http://localhost:5000` in your browser (MySQL schema `smartstudy_ai` and the 14 categories will auto-initialize on startup).

---

## Alibaba Cloud ECS deployment

A small, single-instance free-trial deployment recipe is in
[`deploy/alibaba-ecs-free-tier.md`](deploy/alibaba-ecs-free-tier.md). It keeps
SQLite and uploads on a persistent volume to avoid separate paid database and
storage products. It is intended for demos, not high availability. Check the
current Alibaba Cloud account eligibility and checkout total before creating
any resources.

---

## Testing

Run the modular pytest suite (tests schema, auth/CSRF, document extraction, AI study tools, planner/analytics, and SmartReels recommendations):
```powershell
.venv314\Scripts\python.exe -m pytest tests/test_backend_modules.py -v
```

### Runtime note

On Windows, START.bat uses a separate .venv314 environment and leaves the old .venv untouched. Correct local MySQL credentials in .env before launching.




