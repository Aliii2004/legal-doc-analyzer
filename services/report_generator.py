import io
from datetime import datetime
from typing import List, Dict, Any

from docx import Document
from docx.shared import Pt, RGBColor, Cm, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement


# ─── RANGLAR ────────────────────────────────────────────────────────────────
COLOR_PRIMARY = RGBColor(0x1A, 0x56, 0xDB)      # Ko'k — sarlavhalar
COLOR_HIGH_RISK = RGBColor(0xC8, 0x1E, 0x1E)    # Qizil — yuqori xavf
COLOR_MEDIUM_RISK = RGBColor(0xFF, 0x8A, 0x00)  # To'q sariq — o'rta xavf
COLOR_ATTENTION = RGBColor(0x05, 0x96, 0x69)    # Yashil — e'tibor
COLOR_DARK = RGBColor(0x11, 0x18, 0x27)         # Qora — asosiy matn
COLOR_GRAY = RGBColor(0x6B, 0x72, 0x80)         # Kulrang — ikkinchi darajali
COLOR_LIGHT_BG = RGBColor(0xF3, 0xF4, 0xF6)    # Och fon


def _set_cell_bg(cell, color_hex: str):
    """Jadval katakchasi fonini o'rnatish"""
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color_hex)
    tcPr.append(shd)


def _add_horizontal_line(doc: Document):
    """Ajratuvchi chiziq"""
    para = doc.add_paragraph()
    pPr = para._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "1A56DB")
    pBdr.append(bottom)
    pPr.append(pBdr)
    para.paragraph_format.space_before = Pt(0)
    para.paragraph_format.space_after = Pt(6)


def _heading(doc: Document, text: str, level: int = 1):
    """Sarlavha qo'shish"""
    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(12)
    para.paragraph_format.space_after = Pt(4)
    run = para.add_run(text)
    run.bold = True
    if level == 1:
        run.font.size = Pt(14)
        run.font.color.rgb = COLOR_PRIMARY
    elif level == 2:
        run.font.size = Pt(12)
        run.font.color.rgb = COLOR_DARK
    else:
        run.font.size = Pt(11)
        run.font.color.rgb = COLOR_GRAY


def _bullet_item(doc: Document, text: str, color: RGBColor = None, bold: bool = False):
    """Ro'yxat elementi"""
    para = doc.add_paragraph(style="List Bullet")
    run = para.add_run(text)
    run.font.size = Pt(10.5)
    run.bold = bold
    if color:
        run.font.color.rgb = color


def _info_table(doc: Document, rows: List[tuple]):
    """2 ustunli ma'lumot jadvali"""
    table = doc.add_table(rows=len(rows), cols=2)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.LEFT

    for i, (label, value) in enumerate(rows):
        # Label
        cell_label = table.cell(i, 0)
        cell_label.width = Cm(5)
        _set_cell_bg(cell_label, "F3F4F6")
        p = cell_label.paragraphs[0]
        run = p.add_run(label)
        run.bold = True
        run.font.size = Pt(10)
        run.font.color.rgb = COLOR_DARK

        # Value
        cell_val = table.cell(i, 1)
        p2 = cell_val.paragraphs[0]
        run2 = p2.add_run(str(value) if value else "Aniqlanmadi")
        run2.font.size = Pt(10)
        run2.font.color.rgb = COLOR_DARK if value else COLOR_GRAY

    return table


def _score_badge(doc: Document, score: int, explanation: str):
    """Ball ko'rsatuvchi blok"""
    para = doc.add_paragraph()
    # Ball
    run1 = para.add_run(f"  {score}/10  ")
    run1.bold = True
    run1.font.size = Pt(14)
    if score >= 8:
        run1.font.color.rgb = COLOR_ATTENTION
    elif score >= 5:
        run1.font.color.rgb = RGBColor(0xFF, 0x8A, 0x00)
    else:
        run1.font.color.rgb = COLOR_HIGH_RISK

    run2 = para.add_run(f"  —  {explanation}")
    run2.font.size = Pt(10)
    run2.font.color.rgb = COLOR_GRAY
    para.paragraph_format.space_before = Pt(4)
    para.paragraph_format.space_after = Pt(8)


def _risk_block(doc: Document, risks: list, level: str):
    """Xavf bloklari"""
    if not risks:
        return

    icons = {"high": "⚠️ YUQORI XAVF", "medium": "🔶 O'RTA XAVF", "attention": "📌 E'TIBOR"}
    colors = {"high": COLOR_HIGH_RISK, "medium": COLOR_MEDIUM_RISK, "attention": COLOR_ATTENTION}

    for item in risks:
        para = doc.add_paragraph()
        run_icon = para.add_run(f"{icons.get(level, level)}: ")
        run_icon.bold = True
        run_icon.font.size = Pt(10)
        run_icon.font.color.rgb = colors.get(level, COLOR_DARK)

        clause = item.get("clause", "")
        risk_text = item.get("risk", item.get("note", ""))
        run_text = para.add_run(f"{clause} — {risk_text}")
        run_text.font.size = Pt(10)
        run_text.font.color.rgb = COLOR_DARK
        para.paragraph_format.left_indent = Cm(0.5)
        para.paragraph_format.space_after = Pt(3)


# ─── ASOSIY FUNKSIYA ─────────────────────────────────────────────────────────

def generate_report_docx(
    analyses: List[Dict[str, Any]],
    filenames: List[str],
    report_language: str = "ru",
) -> bytes:
    """
    Barcha hujjatlar tahlilidan bitta professional DOCX report yaratish.
    """
    doc = Document()

    # ── Sahifa sozlamalari
    section = doc.sections[0]
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(3)
    section.right_margin = Cm(2)

    # ── Normal stil sozlamalari
    style = doc.styles["Normal"]
    style.font.name = "Arial"
    style.font.size = Pt(10.5)

    # ═══════════════════════════════════════════════
    # ТИТУЛЬНАЯ СТРАНИЦА / COVER PAGE
    # ═══════════════════════════════════════════════
    cover = doc.add_paragraph()
    cover.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cover.paragraph_format.space_before = Pt(60)
    run = cover.add_run("YURIDIK HUJJATLAR TAHLILI")
    run.bold = True
    run.font.size = Pt(22)
    run.font.color.rgb = COLOR_PRIMARY

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub_run = sub.add_run("Legal Document Analysis Report")
    sub_run.font.size = Pt(13)
    sub_run.font.color.rgb = COLOR_GRAY

    date_para = doc.add_paragraph()
    date_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    date_para.paragraph_format.space_before = Pt(20)
    date_run = date_para.add_run(f"Sana: {datetime.now().strftime('%d.%m.%Y %H:%M')}")
    date_run.font.size = Pt(11)
    date_run.font.color.rgb = COLOR_DARK

    count_para = doc.add_paragraph()
    count_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    count_run = count_para.add_run(f"Tahlil qilingan hujjatlar soni: {len(analyses)}")
    count_run.font.size = Pt(11)
    count_run.font.color.rgb = COLOR_DARK

    doc.add_page_break()

    # ═══════════════════════════════════════════════
    # MUNDARIJA UMUMIY XULOSASI
    # ═══════════════════════════════════════════════
    _heading(doc, "📋 UMUMIY KO'RINISH", level=1)
    _add_horizontal_line(doc)

    summary_data = []
    for i, (analysis, fname) in enumerate(zip(analyses, filenames), 1):
        score = analysis.get("overall_score", 0)
        doc_type = analysis.get("document_type", "Noma'lum")
        summary_data.append((f"{i}. {fname}", f"{doc_type} | Ball: {score}/10"))

    _info_table(doc, summary_data)
    doc.add_paragraph()
    doc.add_page_break()

    # ═══════════════════════════════════════════════
    # HAR BIR HUJJAT UCHUN REPORT
    # ═══════════════════════════════════════════════
    for doc_num, (analysis, filename) in enumerate(zip(analyses, filenames), 1):

        # ── Fayl sarlavhasi
        title_para = doc.add_paragraph()
        title_run = title_para.add_run(
            f"{'━' * 3} HUJJAT {doc_num}: {filename} {'━' * 3}"
        )
        title_run.bold = True
        title_run.font.size = Pt(13)
        title_run.font.color.rgb = COLOR_PRIMARY
        title_para.paragraph_format.space_before = Pt(6)
        title_para.paragraph_format.space_after = Pt(6)

        # ── 1. UMUMIY MA'LUMOT
        _heading(doc, "1. UMUMIY MA'LUMOT", level=2)

        parties_str = ", ".join(
            [f"{p.get('role', '')}: {p.get('name', '')}" for p in analysis.get("parties", [])]
        ) or "Aniqlanmadi"

        _info_table(doc, [
            ("Hujjat turi", analysis.get("document_type", "Aniqlanmadi")),
            ("Hujjat raqami", analysis.get("document_number", "Aniqlanmadi")),
            ("Hujjat sanasi", analysis.get("document_date", "Aniqlanmadi")),
            ("Tomonlar", parties_str),
            ("Hujjat tili", analysis.get("detected_language", "").upper()),
            ("Sahifalar soni", str(analysis.get("page_count", "?"))),
        ])
        doc.add_paragraph()

        # ── 2. ASOSIY MAZMUN
        _heading(doc, "2. ASOSIY MAZMUN", level=2)

        doc.add_paragraph(analysis.get("subject_and_purpose", "Aniqlanmadi"))

        if analysis.get("key_terms"):
            _heading(doc, "Asosiy shartlar:", level=3)
            for term in analysis["key_terms"]:
                _bullet_item(doc, term)

        if analysis.get("important_dates"):
            _heading(doc, "Muhim sanalar va muddatlar:", level=3)
            date_rows = [(d.get("description", ""), d.get("date", "")) for d in analysis["important_dates"]]
            if date_rows:
                _info_table(doc, date_rows)

        if analysis.get("financial_terms"):
            _heading(doc, "Moliyaviy shartlar:", level=3)
            fin_rows = [(f.get("description", ""), f.get("amount", "")) for f in analysis["financial_terms"]]
            if fin_rows:
                _info_table(doc, fin_rows)

        doc.add_paragraph()

        # ── 3. HUQUQIY TAHLIL
        _heading(doc, "3. HUQUQIY TAHLIL", level=2)

        if analysis.get("applicable_laws"):
            _heading(doc, "Qo'llaniladigan qonunchilik:", level=3)
            for law in analysis["applicable_laws"]:
                _bullet_item(doc, law)

        rights = analysis.get("rights_and_obligations", {})
        parties_list = analysis.get("parties", [])
        p1_name = parties_list[0].get("name", "1-tomon") if len(parties_list) > 0 else "1-tomon"
        p2_name = parties_list[1].get("name", "2-tomon") if len(parties_list) > 1 else "2-tomon"

        if rights.get("party1_rights") or rights.get("party1_obligations"):
            _heading(doc, f"{p1_name}:", level=3)
            for r in rights.get("party1_rights", []):
                _bullet_item(doc, f"✓ Haq: {r}", color=COLOR_ATTENTION)
            for o in rights.get("party1_obligations", []):
                _bullet_item(doc, f"• Majburiyat: {o}")

        if rights.get("party2_rights") or rights.get("party2_obligations"):
            _heading(doc, f"{p2_name}:", level=3)
            for r in rights.get("party2_rights", []):
                _bullet_item(doc, f"✓ Haq: {r}", color=COLOR_ATTENTION)
            for o in rights.get("party2_obligations", []):
                _bullet_item(doc, f"• Majburiyat: {o}")

        if analysis.get("restrictions"):
            _heading(doc, "Cheklovlar va taqiqlar:", level=3)
            for restr in analysis["restrictions"]:
                _bullet_item(doc, restr, color=COLOR_HIGH_RISK)

        doc.add_paragraph()

        # ── 4. XAVF TAHLILI
        _heading(doc, "4. XAVF TAHLILI", level=2)

        risks = analysis.get("risks", {})
        has_risks = any([risks.get("high"), risks.get("medium"), risks.get("attention")])

        if has_risks:
            _risk_block(doc, risks.get("high", []), "high")
            _risk_block(doc, risks.get("medium", []), "medium")
            _risk_block(doc, risks.get("attention", []), "attention")
        else:
            doc.add_paragraph("Muhim xavflar aniqlanmadi.")

        doc.add_paragraph()

        # ── 5. XULOSA VA TAVSIYALAR
        _heading(doc, "5. XULOSA VA TAVSIYALAR", level=2)

        _heading(doc, "Umumiy baho:", level=3)
        _score_badge(doc, analysis.get("overall_score", 0), analysis.get("score_explanation", ""))

        if analysis.get("conclusions"):
            _heading(doc, "Xulosalar:", level=3)
            for concl in analysis["conclusions"]:
                _bullet_item(doc, concl, bold=False)

        if analysis.get("recommendations"):
            _heading(doc, "Tavsiyalar:", level=3)
            for rec in analysis["recommendations"]:
                _bullet_item(doc, f"→ {rec}", color=COLOR_PRIMARY)

        # ── Hujjatlar orasida ajratuvchi
        if doc_num < len(analyses):
            doc.add_page_break()

    # ── Footer: oxirgi sahifa
    doc.add_page_break()
    footer_para = doc.add_paragraph()
    footer_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer_para.paragraph_format.space_before = Pt(100)
    footer_run = footer_para.add_run(
        f"© Legal Doc Analyzer | Yaratilgan: {datetime.now().strftime('%d.%m.%Y %H:%M')} | "
        f"Jami {len(analyses)} ta hujjat tahlil qilindi"
    )
    footer_run.font.size = Pt(9)
    footer_run.font.color.rgb = COLOR_GRAY

    # Bytes ga o'girish
    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer.read()
