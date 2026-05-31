from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery

from database.models import User
from bot.keyboards.inline import main_menu_keyboard, drive_connected_keyboard, language_keyboard
from database.crud import update_user_language

router = Router()

WELCOME_TEXT = """
👋 <b>Xush kelibsiz, {name}!</b>

🏛 <b>Legal Doc Analyzer</b> — yuridik hujjatlarni AI yordamida professional tahlil qiluvchi bot.

<b>Nima qila oladi:</b>
📄 PDF va DOCX formatdagi hujjatlarni qabul qiladi
🧠 Gemini AI orqali chuqur yuridik tahlil qiladi
📊 Har bir hujjat uchun to'liq hisobot yozadi
☁️ Hisobotni Google Drive'ingizga saqlaydi
📬 Va sizga to'g'ridan-to'g'ri yuboradi

<b>Boshlash uchun:</b>
1️⃣ Google Drive'ingizni ulang
2️⃣ Hujjatlarni yuboring (10-15 tagacha)
3️⃣ "Tahlil boshlash" tugmasini bosing
✅ Tayyor!
"""

HELP_TEXT = """
📖 <b>Qo'llanma</b>

<b>Buyruqlar:</b>
/start — Bosh menyu
/status — Drive holati va sozlamalar
/cancel — Joriy operatsiyani bekor qilish

<b>Qo'llab-quvvatlanadigan formatlar:</b>
• PDF (.pdf)
• Word (.docx)

<b>Cheklovlar:</b>
• Maksimal fayl hajmi: 20 MB
• Sessiyada maksimal fayllar: 20 ta
• Bepul API: 50 so'rov/kun

<b>Muammo bo'lsa:</b>
Drive'ni qayta ulashga harakat qiling yoki /start ni bosing.
"""


@router.message(CommandStart())
async def cmd_start(message: Message, db_user: User, **kwargs):
    name = message.from_user.full_name or "Foydalanuvchi"

    if db_user.is_drive_connected:
        keyboard = drive_connected_keyboard()
        status = f"\n\n✅ <b>Google Drive ulangan:</b> {db_user.google_email}"
    else:
        keyboard = main_menu_keyboard()
        status = "\n\n⚠️ <b>Google Drive ulanmagan.</b> Boshlash uchun ulanh."

    await message.answer(
        WELCOME_TEXT.format(name=name) + status,
        reply_markup=keyboard,
        parse_mode="HTML",
    )


@router.message(Command("status"))
async def cmd_status(message: Message, db_user: User, **kwargs):
    lang_map = {"uz": "🇺🇿 O'zbekcha", "ru": "🇷🇺 Ruscha", "en": "🇬🇧 Inglizcha", "auto": "🔄 Avtomatik"}

    drive_status = (
        f"✅ Ulangan: {db_user.google_email}"
        if db_user.is_drive_connected
        else "❌ Ulanmagan"
    )

    text = (
        f"⚙️ <b>Sozlamalar</b>\n\n"
        f"☁️ Google Drive: {drive_status}\n"
        f"🌐 Hisobot tili: {lang_map.get(db_user.report_language, 'Avtomatik')}\n"
    )
    await message.answer(text, parse_mode="HTML", reply_markup=drive_connected_keyboard() if db_user.is_drive_connected else main_menu_keyboard())


@router.callback_query(lambda c: c.data == "help")
async def cb_help(callback: CallbackQuery, **kwargs):
    await callback.message.answer(HELP_TEXT, parse_mode="HTML")
    await callback.answer()


@router.callback_query(lambda c: c.data == "select_language")
async def cb_select_language(callback: CallbackQuery, **kwargs):
    await callback.message.answer(
        "🌐 <b>Hisobot tilini tanlang:</b>\n\n"
        "• <b>Avtomatik</b> — hujjat tiliga qarab aniqlanadi\n"
        "• <b>O'zbekcha</b> — barcha hisobotlar o'zbekcha\n"
        "• <b>Ruscha</b> — barcha hisobotlar ruscha\n"
        "• <b>Inglizcha</b> — barcha hisobotlar inglizcha",
        reply_markup=language_keyboard(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(lambda c: c.data and c.data.startswith("lang_"))
async def cb_set_language(callback: CallbackQuery, db_user: User, db, **kwargs):
    lang = callback.data.replace("lang_", "")
    lang_map = {"uz": "🇺🇿 O'zbekcha", "ru": "🇷🇺 Ruscha", "en": "🇬🇧 Inglizcha", "auto": "🔄 Avtomatik"}

    await update_user_language(db, db_user.id, lang)
    await callback.message.answer(
        f"✅ Hisobot tili o'zgartirildi: <b>{lang_map.get(lang, lang)}</b>",
        parse_mode="HTML",
    )
    await callback.answer()
