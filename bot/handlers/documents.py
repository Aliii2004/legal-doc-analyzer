from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command

from config.settings import settings
from database.models import User, SessionStatus
from database.crud import (
    create_session, get_active_session, add_document_to_session,
    get_session_documents, update_session_status,
)
from bot.keyboards.inline import analyze_keyboard, main_menu_keyboard

router = Router()

SUPPORTED_EXTENSIONS = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/msword": "docx",
}


def get_file_type(document) -> str | None:
    """Fayl turini aniqlash"""
    mime = document.mime_type or ""
    ext = (document.file_name or "").lower().split(".")[-1]

    if mime in SUPPORTED_EXTENSIONS:
        return SUPPORTED_EXTENSIONS[mime]
    if ext in ("pdf",):
        return "pdf"
    if ext in ("docx", "doc"):
        return "docx"
    return None


@router.message(F.document)
async def handle_document(message: Message, db_user: User, db, **kwargs):
    """Hujjat qabul qilish"""

    # Drive ulanganmi?
    if not db_user.is_drive_connected:
        await message.answer(
            "⚠️ Avval Google Drive'ingizni ulang!\n"
            "/start → ☁️ Google Drive ulash",
            parse_mode="HTML",
            reply_markup=main_menu_keyboard(),
        )
        return

    doc = message.document

    # Fayl turi tekshirish
    file_type = get_file_type(doc)
    if not file_type:
        await message.answer(
            "❌ <b>Qo'llab-quvvatlanmagan format!</b>\n"
            "Faqat <b>PDF</b> va <b>DOCX</b> fayllar qabul qilinadi.",
            parse_mode="HTML",
        )
        return

    # Fayl hajmi tekshirish
    max_bytes = settings.max_file_size_mb * 1024 * 1024
    if doc.file_size and doc.file_size > max_bytes:
        await message.answer(
            f"❌ Fayl hajmi {settings.max_file_size_mb} MB dan katta!\n"
            f"Hujjatni siqib qayta yuboring.",
        )
        return

    # Aktiv sessiya topish yoki yaratish
    session = await get_active_session(db, db_user.id)
    if not session:
        session = await create_session(db, db_user.id)

    # Fayllar soni tekshirish
    existing_docs = await get_session_documents(db, session.id)
    if len(existing_docs) >= settings.max_files_per_session:
        await message.answer(
            f"⚠️ Maksimal {settings.max_files_per_session} ta fayl yuborish mumkin.\n"
            f"Tahlilni boshlash uchun quyidagi tugmani bosing.",
            reply_markup=analyze_keyboard(len(existing_docs)),
        )
        return

    # Hujjatni DB ga qo'shish
    filename = doc.file_name or f"hujjat_{len(existing_docs)+1}.{file_type}"
    await add_document_to_session(
        db,
        session_id=session.id,
        telegram_file_id=doc.file_id,
        filename=filename,
        file_type=file_type,
        file_size=doc.file_size,
        order_index=len(existing_docs),
    )

    total_docs = len(existing_docs) + 1

    await message.answer(
        f"📄 <b>{filename}</b> qabul qilindi.\n"
        f"Jami: <b>{total_docs}</b> ta fayl tayyor.\n\n"
        f"Yana fayl yuboring yoki tahlilni boshlang 👇",
        parse_mode="HTML",
        reply_markup=analyze_keyboard(total_docs),
    )


@router.callback_query(lambda c: c.data == "start_analysis")
async def cb_start_analysis(callback: CallbackQuery, db_user: User, db, **kwargs):
    """Tahlilni boshlash"""
    from tasks.analyze import process_analysis_session

    if not db_user.is_drive_connected:
        await callback.answer("❌ Drive ulanmagan!", show_alert=True)
        return

    session = await get_active_session(db, db_user.id)
    if not session:
        await callback.answer("❌ Fayl topilmadi. Avval hujjat yuboring.", show_alert=True)
        return

    docs = await get_session_documents(db, session.id)
    if not docs:
        await callback.answer("❌ Sessiyada hujjat yo'q.", show_alert=True)
        return

    # Sessiyani analyzing ga o'tkazish (yangi fayllar qabul qilinmasin)
    await update_session_status(db, session.id, SessionStatus.ANALYZING)

    # Celery task ishga tushirish
    process_analysis_session.delay(session.id, settings.telegram_bot_token)

    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        f"🚀 <b>Tahlil boshlandi!</b>\n\n"
        f"📁 {len(docs)} ta hujjat navbatga qo'yildi.\n"
        f"⏳ Natija tayyor bo'lgach avtomatik yuboriladi.\n\n"
        f"Taxminiy vaqt: <b>{len(docs) * 1}-{len(docs) * 2} daqiqa</b>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(lambda c: c.data == "clear_files")
async def cb_clear_files(callback: CallbackQuery, db_user: User, db, **kwargs):
    """Fayllarni tozalash"""
    session = await get_active_session(db, db_user.id)
    if session:
        await update_session_status(db, session.id, SessionStatus.FAILED,
                                     error_message="User tomonidan bekor qilindi")

    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        "🗑 <b>Barcha fayllar tozalandi.</b>\n"
        "Yangi hujjatlarni yuboring.",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, db_user: User, db, **kwargs):
    session = await get_active_session(db, db_user.id)
    if session:
        await update_session_status(db, session.id, SessionStatus.FAILED,
                                     error_message="User tomonidan bekor qilindi")
        await message.answer("✅ Bekor qilindi. Yangi hujjat yuboring.")
    else:
        await message.answer("Faol sessiya yo'q.")
