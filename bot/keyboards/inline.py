from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder


def main_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="☁️ Google Drive ulash", callback_data="connect_drive")
    )
    builder.row(
        InlineKeyboardButton(text="🌐 Hisobot tili", callback_data="select_language"),
        InlineKeyboardButton(text="ℹ️ Yordam", callback_data="help"),
    )
    return builder.as_markup()


def drive_connected_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🔄 Drive'ni qayta ulash", callback_data="connect_drive")
    )
    builder.row(
        InlineKeyboardButton(text="🌐 Hisobot tili", callback_data="select_language"),
        InlineKeyboardButton(text="ℹ️ Yordam", callback_data="help"),
    )
    return builder.as_markup()


def analyze_keyboard(file_count: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text=f"🔍 Tahlil boshlash ({file_count} ta fayl)",
            callback_data="start_analysis"
        )
    )
    builder.row(
        InlineKeyboardButton(text="🗑 Fayllarni tozalash", callback_data="clear_files")
    )
    return builder.as_markup()


def language_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🇺🇿 O'zbekcha", callback_data="lang_uz"),
        InlineKeyboardButton(text="🇷🇺 Ruscha", callback_data="lang_ru"),
        InlineKeyboardButton(text="🇬🇧 Inglizcha", callback_data="lang_en"),
    )
    builder.row(
        InlineKeyboardButton(text="🔄 Avtomatik (hujjat tili)", callback_data="lang_auto")
    )
    return builder.as_markup()


def cancel_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="❌ Bekor qilish", callback_data="cancel")
    )
    return builder.as_markup()
