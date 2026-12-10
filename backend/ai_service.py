import json
import re
from typing import Any
from urllib.parse import urlparse, parse_qs
from flask import current_app


class AIServiceError(Exception):
    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message)
        self.status_code = status_code


NOTE_TYPE_INSTRUCTIONS = {
    "short": "Create concise, high-impact short revision notes with crisp bullet points.",
    "detailed": "Create comprehensive, well-structured detailed study notes covering concepts, mechanisms, and nuances.",
    "important_points": "Extract the most critical exam-worthy points, key takeaways, and must-remember facts.",
    "definitions": "Extract and clearly define all key terms, concepts, formulas, and terminology.",
    "examples": "Explain the core concepts using clear, practical, real-world and academic examples.",
    "topic_wise": "Organize the notes cleanly by topic/heading with clear summaries under each topic.",
    "exam_oriented": "Create exam-oriented notes highlighting likely questions, common traps, key formulas, and quick-recall points.",
}


def _get_gemini_client():
    api_key = (current_app.config.get("GEMINI_API_KEY") or "").strip()
    if not api_key or api_key == "your_google_gemini_api_key":
        raise AIServiceError(
            "Google Gemini API key is not configured. Please set GEMINI_API_KEY in your .env file to use AI generation.",
            status_code=503,
        )
    try:
        from google import genai
        return genai.Client(api_key=api_key)
    except Exception as exc:
        raise AIServiceError(f"Failed to initialize Gemini client: {exc}", status_code=503) from exc


def is_ai_configured() -> bool:
    api_key = (current_app.config.get("GEMINI_API_KEY") or "").strip()
    return bool(api_key and api_key != "your_google_gemini_api_key")


def _gemini_model_candidates() -> list[str]:
    primary_model = current_app.config.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
    return list(dict.fromkeys(
        model for model in (
            primary_model,
            "gemini-3.8-flash",
            "gemini-3.6-flash",
            "gemini-3.5-flash-lite",
        ) if model
    ))


def _generate_content_with_fallback(client, contents, config=None, failure_context="Gemini AI request failed") -> str:
    """Try a backup model when the configured model is missing or temporarily overloaded."""
    last_exc = None
    saw_unavailable = False
    for model in _gemini_model_candidates():
        try:
            options = {"model": model, "contents": contents}
            if config is not None:
                options["config"] = config
            response = client.models.generate_content(**options)
            result = (getattr(response, "text", None) or "").strip()
            if not result:
                raise AIServiceError("Gemini returned an empty response. Please try again.", status_code=502)
            return result
        except AIServiceError:
            raise
        except Exception as exc:
            last_exc = exc
            message = str(exc).upper()
            saw_unavailable = saw_unavailable or "503" in message or "UNAVAILABLE" in message
            if any(marker in message for marker in ("404", "NOT_FOUND", "503", "UNAVAILABLE")):
                continue
            raise AIServiceError(f"{failure_context}: {exc}", status_code=502) from exc

    if saw_unavailable:
        raise AIServiceError(
            "Gemini is temporarily overloaded on the available models. Please wait a moment and retry.",
            status_code=503,
        ) from last_exc
    raise AIServiceError(
        "Gemini could not use the configured model or its backup. Check the model setting and try again.",
        status_code=502,
    ) from last_exc


def _call_gemini(prompt: str, system_instruction: str | None = None) -> str:
    client = _get_gemini_client()
    from google.genai import types
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=0.4,
    ) if system_instruction else types.GenerateContentConfig(temperature=0.4)
    return _generate_content_with_fallback(client, prompt, config=config)


def _youtube_video_id(video_url: str) -> str:
    """Validate a public YouTube URL and return its video ID."""
    parsed = urlparse((video_url or "").strip())
    host = (parsed.hostname or "").lower().rstrip(".")
    allowed_hosts = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be"}
    if parsed.scheme != "https" or host not in allowed_hosts or parsed.username or parsed.password:
        raise ValueError("Please enter a valid HTTPS YouTube video link.")

    video_id = ""
    if host.endswith("youtu.be"):
        video_id = parsed.path.strip("/").split("/")[0]
    elif parsed.path == "/watch":
        video_id = (parse_qs(parsed.query).get("v") or [""])[0]
    else:
        match = re.fullmatch(r"/(?:shorts|embed|live)/([A-Za-z0-9_-]{11})/?", parsed.path)
        if match:
            video_id = match.group(1)

    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise ValueError("Please enter a valid YouTube video link.")
    return video_id


def generate_notes_from_youtube(
    video_url: str,
    note_type: str = "short",
    subject: str = "General",
    topic: str = "",
    language: str = "English",
) -> str:
    video_id = _youtube_video_id(video_url)
    style_hint = NOTE_TYPE_INSTRUCTIONS.get(note_type, NOTE_TYPE_INSTRUCTIONS["short"])
    prompt = f"""You are SmartStudy AI, an expert academic tutor.
Watch and understand the public YouTube study video provided with this request, then create study notes.
Task: {style_hint}
Subject: {subject}
Focus Topic: {topic or 'All key topics in the video'}
Output Language: {language}

Format cleanly in Markdown with clear headings, bullet points, and bold key terms. Include important definitions, steps, examples, and formulas that are actually explained in the video. Do not invent details. If speech or a section is unclear, say so briefly.
"""
    client = _get_gemini_client()
    try:
        from google.genai import types
        return _generate_content_with_fallback(
            client,
            types.Content(parts=[
                types.Part(file_data=types.FileData(file_uri=video_url.strip())),
                types.Part(text=prompt),
            ]),
            failure_context="Gemini could not process this YouTube video",
        )
    except AIServiceError:
        raise
    except Exception as exc:
        raise AIServiceError(f"Gemini could not process this YouTube video: {exc}", status_code=502) from exc


def _extract_json_payload(raw_text: str) -> Any:
    """Parse JSON from a model response, stripping markdown code fences if present."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Attempt to locate first [ or {
        start_arr = cleaned.find("[")
        start_obj = cleaned.find("{")
        starts = [i for i in (start_arr, start_obj) if i != -1]
        if starts:
            start = min(starts)
            end = max(cleaned.rfind("]"), cleaned.rfind("}"))
            if end > start:
                return json.loads(cleaned[start:end + 1])
        raise AIServiceError("AI returned malformed structured output. Please retry.", status_code=502)


def retrieve_relevant_context(material_text: str, query: str, max_chars: int = 18000) -> str:
    """Select the most relevant sections of a study material for a user query."""
    if not material_text:
        return ""
    if len(material_text) <= max_chars:
        return material_text

    keywords = {w.lower() for w in re.findall(r"[a-zA-Z0-9]{3,}", query)}
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", material_text) if p.strip()]
    if not keywords or not paragraphs:
        return material_text[:max_chars]

    scored = []
    for idx, para in enumerate(paragraphs):
        lower = para.lower()
        score = sum(lower.count(kw) for kw in keywords)
        scored.append((score, idx, para))

    scored.sort(key=lambda x: (-x[0], x[1]))
    chosen = []
    total_len = 0
    for score, idx, para in scored:
        if total_len + len(para) + 2 > max_chars:
            continue
        chosen.append((idx, para))
        total_len += len(para) + 2

    chosen.sort(key=lambda x: x[0])
    return "\n\n".join(p for _, p in chosen)


def generate_notes(
    source_text: str,
    note_type: str = "short",
    subject: str = "General",
    topic: str = "",
    language: str = "English",
) -> str:
    style_hint = NOTE_TYPE_INSTRUCTIONS.get(note_type, NOTE_TYPE_INSTRUCTIONS["short"])
    excerpt = source_text[:28000]
    prompt = f"""You are SmartStudy AI, an expert academic tutor.
Task: {style_hint}
Subject: {subject}
Focus Topic: {topic or 'All key topics in the material'}
Output Language: {language}

Format cleanly in Markdown with clear headings, bullet points, and bold key terms.
Base the notes strictly on the provided study material.

STUDY MATERIAL:
{excerpt}
"""
    return _call_gemini(prompt)


def generate_flashcards(
    source_text: str,
    subject: str = "General",
    topic: str = "",
    count: int = 8,
    language: str = "English",
) -> list[dict]:
    count = max(3, min(20, int(count)))
    excerpt = source_text[:24000]
    prompt = f"""You are SmartStudy AI. Generate {count} high-quality study flashcards from the material below.
Subject: {subject}
Topic focus: {topic or 'Key concepts'}
Language: {language}

Return ONLY a valid JSON array of objects, each with keys:
- "topic": short topic label (2-5 words)
- "question": clear active-recall question or prompt
- "answer": concise, accurate answer

STUDY MATERIAL:
{excerpt}
"""
    raw = _call_gemini(prompt)
    data = _extract_json_payload(raw)
    if not isinstance(data, list):
        raise AIServiceError("Expected a list of flashcards from AI.", status_code=502)

    cards = []
    for item in data[:count]:
        if isinstance(item, dict) and item.get("question") and item.get("answer"):
            cards.append({
                "topic": str(item.get("topic") or topic or subject or "General")[:180],
                "question": str(item["question"]).strip(),
                "answer": str(item["answer"]).strip(),
            })
    if not cards:
        raise AIServiceError("AI could not extract valid flashcards from the text.", status_code=502)
    return cards


def generate_quiz(
    source_text: str,
    subject: str = "General",
    topic: str = "",
    difficulty: str = "Medium",
    count: int = 5,
    language: str = "English",
) -> list[dict]:
    count = max(2, min(15, int(count)))
    if difficulty not in ("Easy", "Medium", "Hard"):
        difficulty = "Medium"
    excerpt = source_text[:24000]
    prompt = f"""You are SmartStudy AI. Create {count} multiple-choice questions ({difficulty} difficulty) strictly based on the study material below.
Subject: {subject}
Topic focus: {topic or 'Core concepts'}
Language: {language}

Return ONLY a valid JSON array of objects with exact keys:
- "question_text": string
- "option_a": string
- "option_b": string
- "option_c": string
- "option_d": string
- "correct_option": one of "A", "B", "C", or "D"
- "explanation": concise explanation of why the correct option is right
- "topic": short topic name (2-5 words)

STUDY MATERIAL:
{excerpt}
"""
    raw = _call_gemini(prompt)
    data = _extract_json_payload(raw)
    if not isinstance(data, list):
        raise AIServiceError("Expected a list of quiz questions from AI.", status_code=502)

    questions = []
    for item in data[:count]:
        if not isinstance(item, dict):
            continue
        correct = str(item.get("correct_option", "A")).strip().upper()[:1]
        if correct not in ("A", "B", "C", "D"):
            correct = "A"
        if item.get("question_text") and item.get("option_a") and item.get("option_b"):
            questions.append({
                "question_text": str(item["question_text"]).strip(),
                "option_a": str(item.get("option_a", "")).strip()[:500],
                "option_b": str(item.get("option_b", "")).strip()[:500],
                "option_c": str(item.get("option_c", "None of the above")).strip()[:500],
                "option_d": str(item.get("option_d", "All of the above")).strip()[:500],
                "correct_option": correct,
                "explanation": str(item.get("explanation", "")).strip(),
                "topic": str(item.get("topic") or topic or subject or "General")[:180],
            })
    if not questions:
        raise AIServiceError("AI could not generate valid quiz questions.", status_code=502)
    return questions


def answer_study_question(
    question: str,
    material_text: str | None = None,
    material_title: str | None = None,
    recent_history: list[dict] | None = None,
    language: str = "English",
) -> dict:
    """
    Answer a student's question, prioritizing uploaded study material.
    Explicitly states when an answer is not present in the uploaded material.
    """
    history_text = ""
    if recent_history:
        lines = []
        for msg in recent_history[-6:]:
            role = "Student" if msg.get("role") == "user" else "Tutor"
            lines.append(f"{role}: {msg.get('message', '')}")
        history_text = "\n".join(lines)

    if material_text:
        context = retrieve_relevant_context(material_text, question)
        system_instruction = (
            "You are SmartStudy AI, a truthful and encouraging study assistant. "
            "ALWAYS prioritize the uploaded study material provided by the student. "
            "If the answer is NOT present in the uploaded study material, you MUST explicitly state: "
            "'This specific information is not covered in your uploaded study material.' "
            "Do NOT invent or pretend it came from the document. You may then optionally offer a brief general explanation clearly labeled as 'General Knowledge (outside uploaded material)'. "
            f"Respond in {language}. Provide simple explanations, examples when helpful, and suggest 2 helpful follow-up questions at the end."
        )
        prompt = f"""UPLOADED MATERIAL TITLE: {material_title or 'Student Document'}
UPLOADED MATERIAL EXCERPTS:
{context}

RECENT CONVERSATION:
{history_text or 'None'}

STUDENT QUESTION:
{question}

Respond in JSON with keys:
- "answer": markdown string
- "grounded_in_material": boolean (true ONLY if the uploaded material directly contains the answer, false otherwise)
- "follow_up_questions": array of 2 short follow-up question strings
"""
    else:
        system_instruction = (
            "You are SmartStudy AI, a friendly educational tutor. "
            f"Respond in {language} with simple explanations, real-life examples, and suggest 2 follow-up questions."
        )
        prompt = f"""RECENT CONVERSATION:
{history_text or 'None'}

STUDENT QUESTION (No study document selected):
{question}

Respond in JSON with keys:
- "answer": markdown string
- "grounded_in_material": false
- "follow_up_questions": array of 2 short follow-up question strings
"""

    raw = _call_gemini(prompt, system_instruction=system_instruction)
    try:
        parsed = _extract_json_payload(raw)
        if isinstance(parsed, dict) and parsed.get("answer"):
            return {
                "answer": str(parsed["answer"]).strip(),
                "grounded_in_material": bool(parsed.get("grounded_in_material", False)) and bool(material_text),
                "follow_up_questions": [
                    str(q) for q in (parsed.get("follow_up_questions") or [])[:3]
                ],
            }
    except AIServiceError:
        pass

    return {
        "answer": raw,
        "grounded_in_material": bool(material_text),
        "follow_up_questions": [],
    }


def explain_in_language(concept: str, language: str = "Simple English", context_text: str = "") -> str:
    """Explain a difficult concept in Simple English, Hindi, Hinglish, or Marathi."""
    allowed = {"Simple English", "Hindi", "Hinglish", "Marathi", "English"}
    if language not in allowed:
        language = "Simple English"

    prompt = f"""You are SmartStudy AI. Explain the concept below in **{language}** so a beginner student understands it effortlessly.

Concept: {concept}
Additional Context: {context_text[:6000] if context_text else 'None'}

Structure your response with these exact sections in {language}:
1. **Simple Meaning** (in plain, easy words)
2. **Real-Life Example** (relatable everyday analogy)
3. **Step-by-Step Explanation** (numbered clear steps)
4. **Quick Summary** (2-3 crisp takeaway lines)
"""
    return _call_gemini(prompt)
