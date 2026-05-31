import logging
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse

from config.settings import settings
from database.session import AsyncSessionLocal, init_db
from database.crud import update_user_google_tokens
from services.google_auth import exchange_code_for_tokens
from services.state_utils import verify_state

logger = logging.getLogger(__name__)

app = FastAPI(title="Legal Doc Analyzer OAuth", docs_url=None)


SUCCESS_HTML = """
<!DOCTYPE html>
<html lang="uz">
<head>
    <meta charset="UTF-8">
    <title>Muvaffaqiyatli ulandi!</title>
    <style>
        body {{ font-family: Arial, sans-serif; display: flex; justify-content: center;
                align-items: center; min-height: 100vh; margin: 0;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }}
        .card {{ background: white; border-radius: 16px; padding: 40px; text-align: center;
                 max-width: 400px; box-shadow: 0 20px 60px rgba(0,0,0,0.3); }}
        .icon {{ font-size: 64px; margin-bottom: 20px; }}
        h1 {{ color: #1a56db; margin: 0 0 10px; }}
        p {{ color: #6b7280; margin: 0 0 20px; }}
        .email {{ background: #f3f4f6; padding: 10px 20px; border-radius: 8px;
                  color: #374151; font-weight: bold; }}
    </style>
</head>
<body>
    <div class="card">
        <div class="icon">✅</div>
        <h1>Muvaffaqiyatli ulandi!</h1>
        <p>Google Drive'ingiz Legal Doc Analyzer botiga ulandi.</p>
        <div class="email">{email}</div>
        <p style="margin-top: 20px;">Endi Telegram botga qayting va hujjatlarni yuboring.</p>
    </div>
</body>
</html>
"""

ERROR_HTML = """
<!DOCTYPE html>
<html lang="uz">
<head>
    <meta charset="UTF-8">
    <title>Xatolik</title>
    <style>
        body {{ font-family: Arial, sans-serif; display: flex; justify-content: center;
                align-items: center; min-height: 100vh; margin: 0;
                background: #fee2e2; }}
        .card {{ background: white; border-radius: 16px; padding: 40px; text-align: center;
                 max-width: 400px; }}
        .icon {{ font-size: 64px; }}
        h1 {{ color: #c81e1e; }}
        p {{ color: #374151; }}
        .detail {{ background: #f9fafb; border-radius: 8px; padding: 12px;
                   font-family: monospace; font-size: 13px; color: #6b7280;
                   margin-top: 12px; word-break: break-all; }}
    </style>
</head>
<body>
    <div class="card">
        <div class="icon">❌</div>
        <h1>Xatolik yuz berdi</h1>
        <p>Telegram botga qayting va qayta urinib ko'ring.</p>
        <div class="detail">{error}</div>
    </div>
</body>
</html>
"""


@app.on_event("startup")
async def startup():
    await init_db()


@app.get("/oauth/callback", response_class=HTMLResponse)
async def oauth_callback(request: Request):
    """Google OAuth2 callback"""

    # Debug: kelgan parametrlarni log qilish
    logger.info(f"OAuth callback: {dict(request.query_params)}")
    logger.info(f"Request URL: {str(request.url)}")

    code  = request.query_params.get("code")
    state = request.query_params.get("state")
    error = request.query_params.get("error")

    if error:
        return HTMLResponse(ERROR_HTML.format(error=f"Google: {error}"))

    if not code or not state:
        return HTMLResponse(ERROR_HTML.format(error="Noto'g'ri so'rov: code yoki state yo'q"))

    try:
        # Token olish — redirect_uri settings dan olinadi
        logger.info(f"Token olish uchun redirect_uri: {settings.google_redirect_uri}")
        access_token, refresh_token, token_expiry, google_email = exchange_code_for_tokens(code)

        async with AsyncSessionLocal() as db:
            from sqlalchemy import select
            from database.models import User
            result = await db.execute(select(User))
            users = result.scalars().all()

            matched_user = None
            for user in users:
                if verify_state(user.telegram_id, state):
                    matched_user = user
                    break

            if not matched_user:
                logger.error(f"State {state[:20]}... ga mos user topilmadi")
                return HTMLResponse(ERROR_HTML.format(error="Foydalanuvchi topilmadi. Botga qaytib qayta urinib ko'ring."))

            await update_user_google_tokens(
                db,
                user_id=matched_user.id,
                access_token=access_token,
                refresh_token=refresh_token,
                token_expiry=token_expiry,
                google_email=google_email,
            )
            logger.info(f"User {matched_user.telegram_id} ulandi: {google_email}")

        return HTMLResponse(SUCCESS_HTML.format(email=google_email or "Email aniqlanmadi"))

    except Exception as e:
        logger.error(f"OAuth callback xatolik: {e}", exc_info=True)
        return HTMLResponse(ERROR_HTML.format(error=str(e)))


@app.get("/debug/redirect-uri")
async def debug_redirect_uri():
    """Qaysi redirect_uri ishlatilayotganini ko'rish"""
    return {
        "redirect_uri_in_settings": settings.google_redirect_uri,
        "note": "Bu URI Google Cloud Console da ham aynan shunday bo'lishi kerak"
    }


@app.get("/health")
async def health():
    return {"status": "ok", "service": "Legal Doc Analyzer"}