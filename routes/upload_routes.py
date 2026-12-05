import os
import secrets
from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.utils import secure_filename

from backend.auth import login_required
from backend.database import db
from backend.document_reader import DocumentReadError, extract_text_from_file
from models.study_models import StudyMaterial

upload_bp = Blueprint("uploads", __name__, url_prefix="/api/materials")


def _allowed_doc(filename: str) -> str | None:
    if "." not in filename:
        return None
    ext = filename.rsplit(".", 1)[1].lower()
    if ext in current_app.config["ALLOWED_DOC_EXTENSIONS"]:
        return ext
    return None


@upload_bp.route("", methods=["GET"])
@login_required
def list_materials():
    subject = (request.args.get("subject") or "").strip()
    query = StudyMaterial.query.filter_by(user_id=g.user.id)
    if subject:
        query = query.filter(StudyMaterial.subject.ilike(f"%{subject}%"))
    materials = query.order_by(StudyMaterial.created_at.desc()).all()
    return jsonify({"materials": [m.to_dict() for m in materials]})


@upload_bp.route("/<int:material_id>", methods=["GET"])
@login_required
def get_material(material_id: int):
    material = StudyMaterial.query.filter_by(id=material_id, user_id=g.user.id).first()
    if not material:
        return jsonify({"error": "Study material not found."}), 404
    return jsonify({"material": material.to_dict(include_text=True)})


@upload_bp.route("/upload", methods=["POST"])
@login_required
def upload_material():
    if "file" not in request.files:
        return jsonify({"error": "No file part provided."}), 400
    file = request.files["file"]
    if not file or not file.filename:
        return jsonify({"error": "Please choose a file to upload."}), 400

    ext = _allowed_doc(file.filename)
    if not ext:
        return jsonify({"error": "Invalid file type. Allowed formats: PDF, PPT, PPTX, DOC, DOCX."}), 400

    # Check file size safely
    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)
    max_bytes = current_app.config["MAX_DOC_SIZE_BYTES"]
    if file_size <= 0:
        return jsonify({"error": "Uploaded file is empty."}), 400
    if file_size > max_bytes:
        return jsonify({"error": f"File exceeds maximum allowed size ({max_bytes // (1024 * 1024)} MB)."}), 400

    os.makedirs(current_app.config["DOCS_UPLOAD_FOLDER"], exist_ok=True)
    safe_original = secure_filename(file.filename) or f"document.{ext}"
    stored_name = f"u{g.user.id}_{secrets.token_hex(8)}_{safe_original}"
    save_path = os.path.join(current_app.config["DOCS_UPLOAD_FOLDER"], stored_name)
    file.save(save_path)

    try:
        extracted_text, page_count, word_count = extract_text_from_file(save_path, ext)
    except DocumentReadError as exc:
        if os.path.exists(save_path):
            os.remove(save_path)
        return jsonify({"error": str(exc)}), 422

    title = (request.form.get("title") or os.path.splitext(file.filename)[0]).strip()[:255]
    subject = (request.form.get("subject") or "General").strip()[:120]

    material = StudyMaterial(
        user_id=g.user.id,
        title=title or safe_original,
        original_filename=file.filename[:255],
        stored_filename=stored_name,
        file_path=save_path,
        file_type=ext.upper(),
        file_size=file_size,
        subject=subject,
        extracted_text=extracted_text,
        word_count=word_count,
        page_count=page_count,
        status="processed",
    )
    db.session.add(material)
    db.session.commit()
    return jsonify({
        "message": "Study material uploaded and processed successfully.",
        "material": material.to_dict(),
    }), 201


@upload_bp.route("/<int:material_id>", methods=["DELETE"])
@login_required
def delete_material(material_id: int):
    material = StudyMaterial.query.filter_by(id=material_id, user_id=g.user.id).first()
    if not material:
        return jsonify({"error": "Study material not found."}), 404

    if material.file_path and os.path.exists(material.file_path):
        try:
            os.remove(material.file_path)
        except OSError:
            pass

    db.session.delete(material)
    db.session.commit()
    return jsonify({"message": "Study material deleted successfully."})
