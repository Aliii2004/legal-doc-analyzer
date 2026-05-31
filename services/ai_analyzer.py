import json
import re
from typing import Optional

from google import genai
from google.genai import types as genai_types
from langdetect import detect, LangDetectException

from config.settings import settings

_client = genai.Client(api_key=settings.gemini_api_key)


LANGUAGE_NAMES = {
    "uz": "O'zbek",
    "ru": "Ruscha",
    "en": "Inglizcha",
    "auto": "Avtomatik",
}

SYSTEM_PROMPT = """Siz yuridik hujjatlarni tahlil qiluvchi ekspert yuristsiz.
Sizning vazifangiz — berilgan hujjatni chuqur va professional tahlil qilib,
qat'iy belgilangan JSON strukturasida natija qaytarish.

MUHIM QOIDALAR:
1. Faqat JSON qaytaring — boshqa hech narsa yo'q
2. Hujjatda bo'lmagan ma'lumotni to'qib chiqarmang — "Aniqlanmadi" deb yozing
3. Yuridik atamalarni to'g'ri ishlatish
4. Xavf tahlilini jiddiy va aniq qiling
5. Barcha matnni ko'rsatilgan tilda yozing
"""

ANALYSIS_PROMPT_TEMPLATE = """
Quyidagi yuridik hujjatni tahlil qiling va FAQAT JSON formatida natija qaytaring.

HUJJAT NOMI: {filename}
TAHLIL TILI: {language}

HUJJAT MATNI:
{document_text}

QAYTARISH KERAK BO'LGAN JSON STRUKTURASI (hech qanday izoh yoki markdown belgisi qo'shmang):
{{
  "document_type": "Hujjat turi (shartnoma/buyruq/nizom/da'voiya/ishonchnoma/xat va h.k)",
  "document_number": "Hujjat raqami yoki 'Aniqlanmadi'",
  "document_date": "Hujjat sanasi yoki 'Aniqlanmadi'",
  "parties": [
    {{"role": "1-tomon roli", "name": "Tashkilot/shaxs nomi"}},
    {{"role": "2-tomon roli", "name": "Tashkilot/shaxs nomi"}}
  ],
  "detected_language": "uz/ru/en",
  "page_count": {page_count},
  "subject_and_purpose": "Hujjatning asosiy maqsadi va predmeti — 3-5 jumlada",
  "key_terms": [
    "Asosiy shart yoki majburiyat 1",
    "Asosiy shart yoki majburiyat 2",
    "Asosiy shart yoki majburiyat 3"
  ],
  "important_dates": [
    {{"description": "Sana tavsifi", "date": "Sana"}},
    {{"description": "Muddat tavsifi", "date": "Muddat"}}
  ],
  "financial_terms": [
    {{"description": "To'lov tavsifi", "amount": "Summa va valyuta"}}
  ],
  "applicable_laws": [
    "Qo'llaniladigan qonun yoki normativ hujjat 1",
    "Qo'llaniladigan qonun yoki normativ hujjat 2"
  ],
  "rights_and_obligations": {{
    "party1_rights": ["Haq 1", "Haq 2"],
    "party1_obligations": ["Majburiyat 1", "Majburiyat 2"],
    "party2_rights": ["Haq 1", "Haq 2"],
    "party2_obligations": ["Majburiyat 1", "Majburiyat 2"]
  }},
  "restrictions": ["Cheklov yoki taqiq 1", "Cheklov yoki taqiq 2"],
  "risks": {{
    "high": [
      {{"clause": "Band/moddaning tavsifi", "risk": "Xavf tavsifi va sababi"}}
    ],
    "medium": [
      {{"clause": "Band/moddaning tavsifi", "risk": "Xavf tavsifi"}}
    ],
    "attention": [
      {{"clause": "Band tavsifi", "note": "E'tibor berilishi kerak narsa"}}
    ]
  }},
  "overall_score": 7,
  "score_explanation": "Ball asoslari: nima uchun aynan shu ball",
  "conclusions": [
    "Asosiy xulosa 1",
    "Asosiy xulosa 2",
    "Asosiy xulosa 3"
  ],
  "recommendations": [
    "Tavsiya 1 — aniq va amaliy",
    "Tavsiya 2 — aniq va amaliy",
    "Tavsiya 3 — aniq va amaliy"
  ]
}}
"""

LANGUAGE_INSTRUCTION = {
    "uz": "Barcha tahlil matni O'ZBEK tilida bo'lsin.",
    "ru": "Весь анализ должен быть на РУССКОМ языке.",
    "en": "All analysis text must be in ENGLISH.",
}


def detect_language(text: str) -> str:
    """Hujjat tilini aniqlash"""
    try:
        lang = detect(text[:2000])
        if lang in ("uz", "ru", "en"):
            return lang
        if lang in ("tr", "az"):
            return "uz"
        return "ru"
    except LangDetectException:
        return "ru"


def get_report_language(user_pref: str, detected_lang: str) -> str:
    """Report tili: user tanovi yoki avtomatik"""
    if user_pref == "auto":
        return detected_lang
    return user_pref


def _fallback_result(report_language: str, page_count: int, reason: str) -> dict:
    """Xatolikda qaytariladigan minimal natija"""
    return {
        "document_type": "Aniqlanmadi",
        "document_number": "Aniqlanmadi",
        "document_date": "Aniqlanmadi",
        "parties": [],
        "detected_language": report_language,
        "page_count": page_count,
        "subject_and_purpose": f"Tahlil paytida xatolik: {reason}",
        "key_terms": [],
        "important_dates": [],
        "financial_terms": [],
        "applicable_laws": [],
        "rights_and_obligations": {
            "party1_rights": [], "party1_obligations": [],
            "party2_rights": [], "party2_obligations": [],
        },
        "restrictions": [],
        "risks": {"high": [], "medium": [], "attention": []},
        "overall_score": 0,
        "score_explanation": "Tahlil amalga oshmadi",
        "conclusions": ["Hujjat tahlili muvaffaqiyatsiz yakunlandi"],
        "recommendations": ["Hujjatni qayta yuborish tavsiya etiladi"],
    }


def analyze_document(
    document_text: str,
    filename: str,
    page_count: int,
    report_language: str = "ru",
) -> dict:
    """
    Gemini 1.5 Pro orqali hujjatni tahlil qilish.
    Returns: dict (parsed JSON)
    """
    lang_instruction = LANGUAGE_INSTRUCTION.get(report_language, LANGUAGE_INSTRUCTION["ru"])
    language_label = LANGUAGE_NAMES.get(report_language, "Ruscha")

    prompt = ANALYSIS_PROMPT_TEMPLATE.format(
        filename=filename,
        language=f"{language_label} — {lang_instruction}",
        document_text=document_text[:60000],
        page_count=page_count,
    )

    try:
        response = _client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0.1,
                max_output_tokens=settings.gemini_max_tokens,
                response_mime_type="application/json",
            ),
        )
        raw_text = response.text.strip()
    except Exception as e:
        return _fallback_result(report_language, page_count, str(e))

    # JSON tozalash (ehtiyot uchun)
    raw_text = re.sub(r"^```json\s*", "", raw_text)
    raw_text = re.sub(r"\s*```$", "", raw_text)

    try:
        result = json.loads(raw_text)
    except json.JSONDecodeError as e:
        return _fallback_result(report_language, page_count, f"JSON parse xatoligi: {e}")

    return result
