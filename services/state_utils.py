"""
OAuth state token yaratish va tekshirish.
Bot (auth.py) va Webapp (webapp.py) ikkalasi ham shu moduldan foydalanadi.
"""
import hashlib
import hmac
from config.settings import settings


def generate_state(telegram_id: int) -> str:
    """Xavfsiz HMAC-SHA256 state token yaratish"""
    secret = settings.secret_key.encode()
    msg = str(telegram_id).encode()
    return hmac.HMAC(secret, msg, hashlib.sha256).hexdigest()


def verify_state(telegram_id: int, state: str) -> bool:
    """State tokenni constant-time solishtirish (timing attack oldini olish)"""
    expected = generate_state(telegram_id)
    return hmac.compare_digest(expected, state)
