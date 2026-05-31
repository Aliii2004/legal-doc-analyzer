from aiogram import Router, Bot
from aiogram.types import CallbackQuery, Message
from aiogram.filters import Command

from config.settings import settings
from database.models import User
from database.crud import update_user_google_tokens, get_user_by_telegram_id
from services.google_auth import generate_auth_url
from services.state_utils import generate_state, verify_state
from bot.keyboards.inline import drive_connected_keyboard

router = Router()


@router.callback_query(lambda c: c.data == "connect_drive")
async def cb_connect_drive(callback: CallbackQuery, db_user: User, **kwargs):
    """Google Drive ulash linkini yuborish"""
    state = generate_state(db_user.telegram_id)
    auth_url = generate_auth_url(state)

    text = (
        "🔗 <b>Google Drive'ni ulash</b>\n\n"
        "Quyidagi tugmani bosib Google hisobingizga kiring va "
        "<b>Legal Doc Analyzer</b> uchun ruxsat bering.\n\n"
        "⚠️ Bu bot faqat <b>drive.file</b> ruxsatiga ega — "
        "ya'ni faqat o'zi yaratgan fayllarni ko'ra oladi."
    )

    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔑 Google'ga kirish", url=auth_url)],
        [InlineKeyboardButton(text="✅ Ulandim", callback_data="check_drive_connection")],
    ])

    await callback.message.answer(text, reply_markup=keyboard, parse_mode="HTML")
    await callback.answer()


@router.callback_query(lambda c: c.data == "check_drive_connection")
async def cb_check_connection(callback: CallbackQuery, db_user: User, **kwargs):
    """Drive ulangan-ulanmaganini tekshirish"""
    if db_user.is_drive_connected:
        await callback.message.answer(
            f"✅ <b>Google Drive muvaffaqiyatli ulangan!</b>\n"
            f"📧 Email: {db_user.google_email}\n\n"
            f"Endi hujjatlarni yuboring.",
            parse_mode="HTML",
            reply_markup=drive_connected_keyboard(),
        )
    else:
        await callback.message.answer(
            "⚠️ Drive hali ulanmagan. Avval Google'ga kiring.",
            parse_mode="HTML",
        )
    await callback.answer()
