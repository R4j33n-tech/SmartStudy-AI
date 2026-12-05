import os
import re
import fitz  # PyMuPDF
from docx import Document
from pptx import Presentation


class DocumentReadError(Exception):
    pass


def extract_text_from_file(file_path: str, file_ext: str) -> tuple[str, int, int]:
    """
    Extract readable text, page/slide count, and word count from PDF, PPTX, DOCX, PPT, or DOC.
    Returns (text, page_count, word_count).
    """
    ext = file_ext.lower().lstrip(".")
    if not os.path.exists(file_path):
        raise DocumentReadError("Uploaded file could not be found on disk.")

    if ext == "pdf":
        return _read_pdf(file_path)
    if ext == "pptx":
        return _read_pptx(file_path)
    if ext == "docx":
        return _read_docx(file_path)
    if ext in ("ppt", "doc"):
        return _read_legacy_office(file_path, ext)

    raise DocumentReadError(f"Unsupported file format: .{ext}")


def _read_pdf(file_path: str) -> tuple[str, int, int]:
    try:
        doc = fitz.open(file_path)
        pages = []
        for idx, page in enumerate(doc, start=1):
            text = (page.get_text("text") or "").strip()
            if text:
                pages.append(f"--- Page {idx} ---\n{text}")
        page_count = len(doc)
        doc.close()
        full_text = "\n\n".join(pages).strip()
        if not full_text:
            raise DocumentReadError(
                "No selectable text was found in this PDF (it may be a scanned image PDF)."
            )
        return full_text, page_count, len(full_text.split())
    except DocumentReadError:
        raise
    except Exception as exc:
        raise DocumentReadError(f"Failed to read PDF: {exc}") from exc


def _read_pptx(file_path: str) -> tuple[str, int, int]:
    try:
        prs = Presentation(file_path)
        slides_text = []
        for idx, slide in enumerate(prs.slides, start=1):
            parts = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    txt = shape.text_frame.text.strip()
                    if txt:
                        parts.append(txt)
                if shape.has_table:
                    for row in shape.table.rows:
                        row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                        if row_txt:
                            parts.append(row_txt)
            if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                notes = slide.notes_slide.notes_text_frame.text.strip()
                if notes:
                    parts.append(f"[Speaker Notes]: {notes}")
            if parts:
                slides_text.append(f"--- Slide {idx} ---\n" + "\n".join(parts))
        full_text = "\n\n".join(slides_text).strip()
        if not full_text:
            raise DocumentReadError("No readable text found inside the PowerPoint presentation.")
        return full_text, len(prs.slides), len(full_text.split())
    except DocumentReadError:
        raise
    except Exception as exc:
        raise DocumentReadError(f"Failed to read PPTX: {exc}") from exc


def _read_docx(file_path: str) -> tuple[str, int, int]:
    try:
        doc = Document(file_path)
        blocks = []
        for para in doc.paragraphs:
            txt = para.text.strip()
            if txt:
                blocks.append(txt)
        for table in doc.tables:
            for row in table.rows:
                row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_txt:
                    blocks.append(row_txt)
        full_text = "\n\n".join(blocks).strip()
        if not full_text:
            raise DocumentReadError("No readable text found inside the Word document.")
        word_count = len(full_text.split())
        approx_pages = max(1, (word_count + 299) // 300)
        return full_text, approx_pages, word_count
    except DocumentReadError:
        raise
    except Exception as exc:
        raise DocumentReadError(f"Failed to read DOCX: {exc}") from exc


def _read_legacy_office(file_path: str, ext: str) -> tuple[str, int, int]:
    """
    Attempt basic text extraction for legacy binary .doc/.ppt files.
    Recommends .docx/.pptx or .pdf if binary stream yields no readable text.
    """
    try:
        with open(file_path, "rb") as f:
            raw = f.read()
        # Try UTF-16LE runs common in legacy MS Office documents, plus ASCII fallback
        utf16_chunks = re.findall(rb"(?:[\x20-\x7e]\x00){6,}", raw)
        decoded = [chunk.decode("utf-16le", errors="ignore").strip() for chunk in utf16_chunks]
        if not decoded:
            ascii_chunks = re.findall(rb"[\x20-\x7e\r\n]{12,}", raw)
            decoded = [c.decode("ascii", errors="ignore").strip() for c in ascii_chunks]
        cleaned = "\n".join(line for line in decoded if len(line.split()) >= 3)
        if len(cleaned) < 40:
            raise DocumentReadError(
                f"Legacy .{ext} binary format could not be parsed reliably. "
                f"Please convert it to .{ext}x or .pdf and upload again."
            )
        words = len(cleaned.split())
        return cleaned, max(1, (words + 299) // 300), words
    except DocumentReadError:
        raise
    except Exception as exc:
        raise DocumentReadError(f"Failed to read .{ext} file: {exc}") from exc
