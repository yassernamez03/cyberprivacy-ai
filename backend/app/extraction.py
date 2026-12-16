import os
import pymupdf as pdf
from fastapi import HTTPException

SIZE = int(os.getenv("MAX_UPLOAD_MB", "10")) * 1048576
PAGES = int(os.getenv("MAX_PDF_PAGES", "50"))
LIMIT = int(os.getenv("MAX_TEXT_CHARS", "50000"))
pdf.TOOLS.mupdf_display_errors(False)
pdf.TOOLS.mupdf_display_warnings(False)


def canonical(text: str):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if len(text) > LIMIT:
        raise HTTPException(413, "limit")
    if not text.strip():
        raise HTTPException(422, "empty")
    if any(ord(c) < 32 and c not in "\t\n" for c in text):
        raise HTTPException(415, "invalid")
    return text


def parse(name: str, mime: str, data: bytes):
    if len(data) > SIZE:
        raise HTTPException(413, "limit")
    if not data:
        raise HTTPException(422, "empty")
    if (
        name.lower().endswith(".txt")
        and mime in ("text/plain", "application/octet-stream", "")
        and not data.startswith(b"%PDF")
    ):
        try:
            return canonical(data.decode("utf-8-sig"))
        except UnicodeError:
            raise HTTPException(415, "invalid") from None
    if not (
        name.lower().endswith(".pdf")
        and data.startswith(b"%PDF-")
        and mime in ("application/pdf", "application/octet-stream", "")
    ):
        raise HTTPException(415, "invalid")
    try:
        with pdf.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass or doc.metadata.get("encryption"):
                raise HTTPException(422, "encrypted")
            if doc.is_repaired:
                raise HTTPException(422, "invalid")
            if len(doc) > PAGES:
                raise HTTPException(413, "limit")
            parts = []
            for page in doc:
                part = page.get_text()
                if not part.strip() and page.get_images():
                    raise HTTPException(422, "ocr")
                parts.append(part)
                if sum(map(len, parts)) > LIMIT:
                    raise HTTPException(413, "limit")
            if not "".join(parts).strip():
                raise HTTPException(422, "ocr")
            return canonical("\n".join(parts))
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "invalid") from None


def clean_pdf(text):
    """Rebuild only approved text, with no original objects or metadata."""
    import unicodedata

    font = pdf.Font("helv")
    text = unicodedata.normalize("NFC", text.expandtabs(4))
    if any(c != "\n" and not font.has_glyph(ord(c)) for c in text):
        raise HTTPException(422, "glyph")
    with pdf.open() as doc:
        y = 820
        for paragraph in text.split("\n"):
            lines = []
            width = 0
            start = 0
            for i, c in enumerate(paragraph):
                step = font.glyph_advance(ord(c)) * 11
                if width + step > 490:
                    lines.append(paragraph[start:i])
                    start = i
                    width = 0
                width += step
            lines.append(paragraph[start:])
            for line in lines:
                if y > 790:
                    if len(doc) >= PAGES:
                        raise HTTPException(413, "pdf_limit")
                    page = doc.new_page(width=595, height=842)
                    y = 55
                if line:
                    writer = pdf.TextWriter(page.rect)
                    writer.append((50, y), line, font=font, fontsize=11)
                    writer.write_text(page)
                y += 16
        return doc.tobytes(garbage=4, deflate=True)
