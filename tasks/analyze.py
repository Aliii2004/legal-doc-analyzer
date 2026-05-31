import asyncio
import os
import tempfile
from datetime import datetime, timezone
from typing import List

import aiohttp
from celery import Celery
from celery.utils.log import get_task_logger

from config.settings import settings

logger = get_task_logger(__name__)

# Celery app
celery_app = Celery(
    "legal_analyzer",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Tashkent",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,  # Bir vaqtda 1 ta vazifa (AI rate limit)
    task_soft_time_limit=600,      # 10 daqiqa
    task_time_limit=720,           # 12 daqiqa
)


def run_async(coro):
    """Sync kontekstda async kod ishlatish"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, max_retries=2, default_retry_delay=30)
def process_analysis_session(self, session_id: int, bot_token: str):
    """
    Asosiy vazifa: sessiya hujjatlarini tahlil qilib report yaratish
    """
    logger.info(f"Session {session_id} tahlil boshlanmoqda...")

    try:
        result = run_async(_process_session_async(session_id, bot_token))
        return result
    except Exception as exc:
        logger.error(f"Session {session_id} xatolik: {exc}")
        run_async(_mark_session_failed(session_id, str(exc)))
        raise self.retry(exc=exc)


async def _process_session_async(session_id: int, bot_token: str):
    """Async processing logic"""
    from database.session import AsyncSessionLocal
    from database import crud
    from database.models import SessionStatus, DocumentStatus
    from services.document_parser import parse_document
    from services.ai_analyzer import analyze_document, detect_language, get_report_language
    from services.report_generator import generate_report_docx
    from services.google_drive import upload_docx_to_drive

    async with AsyncSessionLocal() as db:
        # Sessiyani yuklash
        session = await crud.get_session_with_docs(db, session_id)
        if not session:
            logger.error(f"Session {session_id} topilmadi")
            return

        user = session.user
        documents = session.documents

        if not documents:
            await crud.update_session_status(db, session_id, SessionStatus.FAILED,
                                              error_message="Hujjatlar topilmadi")
            return

        # Status: analyzing
        await crud.update_session_status(db, session_id, SessionStatus.ANALYZING)

        # Bot orqali jarayon haqida xabar yuborish
        await _send_telegram_message(
            bot_token, user.telegram_id,
            f"⏳ <b>{len(documents)} ta hujjat tahlil qilinmoqda...</b>\n"
            f"Bu bir necha daqiqa olishi mumkin. Kuting..."
        )

        analyses = []
        filenames = []
        report_language = user.report_language or "ru"
        failed_count = 0

        for i, doc in enumerate(sorted(documents, key=lambda x: x.order_index), 1):
            logger.info(f"Hujjat {i}/{len(documents)}: {doc.original_filename}")

            try:
                await crud.update_document_status(db, doc.id, DocumentStatus.PROCESSING)

                # 1. Telegram'dan fayl yuklab olish
                file_bytes = await _download_telegram_file(bot_token, doc.telegram_file_id)

                # 2. Parse qilish
                text, page_count = parse_document(file_bytes, doc.file_type)

                # 3. Til aniqlash
                detected_lang = detect_language(text)
                final_lang = get_report_language(report_language, detected_lang)

                # 4. AI tahlil
                await _send_telegram_message(
                    bot_token, user.telegram_id,
                    f"🔍 <b>{i}/{len(documents)}:</b> {doc.original_filename} tahlil qilinmoqda..."
                )

                analysis = analyze_document(
                    document_text=text,
                    filename=doc.original_filename,
                    page_count=page_count,
                    report_language=final_lang,
                )

                analyses.append(analysis)
                filenames.append(doc.original_filename)

                await crud.update_document_status(
                    db, doc.id, DocumentStatus.COMPLETED,
                    detected_language=detected_lang,
                )

            except Exception as e:
                logger.error(f"Hujjat {doc.original_filename} xatolik: {e}")
                failed_count += 1
                await crud.update_document_status(
                    db, doc.id, DocumentStatus.FAILED,
                    error_message=str(e)
                )
                # Muvaffaqiyatsiz hujjat uchun placeholder
                analyses.append(_error_analysis(doc.original_filename, str(e)))
                filenames.append(doc.original_filename)

        if not analyses:
            raise Exception("Hech bir hujjat tahlil qilinmadi")

        # 5. DOCX report yaratish
        logger.info("DOCX report yaratilmoqda...")
        await _send_telegram_message(
            bot_token, user.telegram_id,
            "📝 <b>Hisobot tayyorlanmoqda...</b>"
        )

        report_bytes = generate_report_docx(analyses, filenames, report_language)

        # 6. Google Drive'ga yuklash
        logger.info("Google Drive'ga yuklanmoqda...")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        report_filename = f"Tahlil_Hisobot_{timestamp}_{len(analyses)}ta_hujjat.docx"

        file_id, web_link, new_token = upload_docx_to_drive(
            access_token=user.google_access_token,
            refresh_token=user.google_refresh_token,
            token_expiry=user.google_token_expiry,
            file_bytes=report_bytes,
            filename=report_filename,
        )

        # Token yangilangan bo'lsa saqlash
        if new_token:
            from database.crud import update_user_google_tokens
            await update_user_google_tokens(
                db, user.id, new_token, user.google_refresh_token, None, user.google_email
            )

        # 7. Sessiyani yakunlash
        await crud.update_session_status(
            db, session_id, SessionStatus.COMPLETED,
            result_drive_url=web_link,
            result_drive_file_id=file_id,
            result_filename=report_filename,
        )

        # 8. Userga natija yuborish
        success_count = len(analyses) - failed_count
        caption = (
            f"✅ <b>Tahlil yakunlandi!</b>\n\n"
            f"📊 <b>Natijalar:</b>\n"
            f"• Tahlil qilindi: <b>{success_count}/{len(documents)}</b> ta hujjat\n"
        )
        if failed_count:
            caption += f"• Xatolik: <b>{failed_count}</b> ta hujjat\n"
        caption += (
            f"\n☁️ <b>Google Drive:</b>\n"
            f"<a href='{web_link}'>{report_filename}</a>\n\n"
            f"📄 Hisobot quyida:"
        )

        # DOCX faylni Telegram'ga yuborish
        await _send_telegram_document(
            bot_token, user.telegram_id,
            report_bytes, report_filename, caption
        )

        logger.info(f"Session {session_id} muvaffaqiyatli yakunlandi")
        return {"status": "success", "session_id": session_id, "drive_link": web_link}


async def _download_telegram_file(bot_token: str, file_id: str) -> bytes:
    """Telegram'dan fayl yuklab olish"""
    async with aiohttp.ClientSession() as client:
        # File path olish
        async with client.get(
            f"https://api.telegram.org/bot{bot_token}/getFile",
            params={"file_id": file_id}
        ) as resp:
            data = await resp.json()
            if not data.get("ok"):
                raise Exception(f"Fayl ma'lumotlarini olishda xatolik: {data}")
            file_path = data["result"]["file_path"]

        # Faylni yuklab olish
        async with client.get(
            f"https://api.telegram.org/file/bot{bot_token}/{file_path}"
        ) as resp:
            if resp.status != 200:
                raise Exception(f"Fayl yuklab olishda xatolik: {resp.status}")
            return await resp.read()


async def _send_telegram_message(bot_token: str, chat_id: int, text: str):
    """Telegram'ga xabar yuborish"""
    async with aiohttp.ClientSession() as client:
        await client.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
        )


async def _send_telegram_document(
    bot_token: str, chat_id: int,
    file_bytes: bytes, filename: str, caption: str
):
    """Telegram'ga dokument yuborish"""
    import aiohttp
    async with aiohttp.ClientSession() as client:
        form = aiohttp.FormData()
        form.add_field("chat_id", str(chat_id))
        form.add_field("caption", caption)
        form.add_field("parse_mode", "HTML")
        form.add_field(
            "document",
            file_bytes,
            filename=filename,
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
        await client.post(
            f"https://api.telegram.org/bot{bot_token}/sendDocument",
            data=form,
        )


async def _mark_session_failed(session_id: int, error: str):
    """Xatolikda sessiyani failed qilish"""
    from database.session import AsyncSessionLocal
    from database import crud
    from database.models import SessionStatus
    async with AsyncSessionLocal() as db:
        await crud.update_session_status(
            db, session_id, SessionStatus.FAILED, error_message=error
        )


def _error_analysis(filename: str, error: str) -> dict:
    """Xatolik bo'lgan hujjat uchun placeholder"""
    return {
        "document_type": "Tahlil qilinmadi",
        "document_number": "—",
        "document_date": "—",
        "parties": [],
        "detected_language": "—",
        "page_count": 0,
        "subject_and_purpose": f"Xatolik yuz berdi: {error}",
        "key_terms": [],
        "important_dates": [],
        "financial_terms": [],
        "applicable_laws": [],
        "rights_and_obligations": {"party1_rights": [], "party1_obligations": [], "party2_rights": [], "party2_obligations": []},
        "restrictions": [],
        "risks": {"high": [], "medium": [], "attention": []},
        "overall_score": 0,
        "score_explanation": "Tahlil amalga oshmadi",
        "conclusions": [f"Hujjat '{filename}' tahlil qilinmadi: {error}"],
        "recommendations": ["Hujjatni qayta yuborish tavsiya etiladi"],
    }
