import os
import tempfile
from pathlib import Path
from typing import Tuple

import fitz  # pymupdf
from docx import Document as DocxDocument


def parse_pdf(file_bytes: bytes) -> str:
    """PDF → matn (pymupdf yordamida)"""
    text_parts = []

    with fitz.open(stream=file_bytes, filetype="pdf") as doc:
        total_pages = len(doc)
        for page_num, page in enumerate(doc, 1):
            # Matn olish
            text = page.get_text("text")

            # Jadvallarni ham olishga harakat
            blocks = page.get_text("blocks")
            if text.strip():
                text_parts.append(f"\n--- Sahifa {page_num}/{total_pages} ---\n{text}")

    full_text = "\n".join(text_parts)

    # Agar matn bo'sh bo'lsa (skanned PDF) — xabar berish
    if not full_text.strip():
        full_text = "[DIQQAT: Bu fayl skanned/rasm formatida. Matn aniqlanmadi. OCR kerak bo'lishi mumkin.]"

    return full_text.strip()


def parse_docx(file_bytes: bytes) -> str:
    """DOCX → matn (python-docx yordamida)"""
    text_parts = []

    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name

    try:
        doc = DocxDocument(tmp_path)

        # Sarlavhalar va paragraflar
        for para in doc.paragraphs:
            if para.text.strip():
                style_name = para.style.name if para.style else ""
                if "Heading" in style_name:
                    level = style_name.replace("Heading ", "").strip()
                    prefix = "#" * min(int(level) if level.isdigit() else 1, 6)
                    text_parts.append(f"\n{prefix} {para.text}")
                else:
                    text_parts.append(para.text)

        # Jadvallar
        for i, table in enumerate(doc.tables, 1):
            text_parts.append(f"\n[JADVAL {i}]")
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                text_parts.append(" | ".join(cells))
            text_parts.append("")

    finally:
        os.unlink(tmp_path)

    full_text = "\n".join(text_parts)
    if not full_text.strip():
        full_text = "[DIQQAT: Hujjatda matn topilmadi.]"

    return full_text.strip()


def parse_document(file_bytes: bytes, file_type: str) -> Tuple[str, int]:
    """
    Hujjatni parse qilish.
    Returns: (extracted_text, page_count)
    """
    file_type = file_type.lower().strip(".")

    if file_type == "pdf":
        text = parse_pdf(file_bytes)
        # Sahifalar sonini hisoblash
        with fitz.open(stream=file_bytes, filetype="pdf") as doc:
            page_count = len(doc)
    elif file_type in ("docx", "doc"):
        text = parse_docx(file_bytes)
        page_count = max(1, len(text) // 3000)  # Taxminiy
    else:
        raise ValueError(f"Qo'llab-quvvatlanmagan fayl turi: {file_type}")

    return text, page_count
