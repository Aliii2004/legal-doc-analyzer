from datetime import datetime
from typing import Optional, Tuple

import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

from config.settings import settings

# Google OAuth2 endpoints
AUTH_URI  = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URI = "https://oauth2.googleapis.com/token"


def generate_auth_url(state: str) -> str:
    """
    User uchun Google login URL yaratish.
    PKCE ishlatilmaydi — oddiy server-side OAuth2 flow.
    """
    import urllib.parse

    params = {
        "client_id":     settings.google_client_id,
        "redirect_uri":  settings.google_redirect_uri,
        "response_type": "code",
        "scope":         " ".join(settings.google_scopes),
        "access_type":   "offline",
        "prompt":        "consent",
        "state":         state,
        "include_granted_scopes": "true",
    }
    return AUTH_URI + "?" + urllib.parse.urlencode(params)


def exchange_code_for_tokens(
    code: str,
) -> Tuple[str, Optional[str], Optional[datetime], Optional[str]]:
    """
    Authorization code → access_token, refresh_token, expiry, email.
    To'g'ridan-to'g'ri HTTP so'rov — PKCE yo'q, flow yo'q.
    """
    resp = requests.post(
        TOKEN_URI,
        data={
            "code":          code,
            "client_id":     settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "redirect_uri":  settings.google_redirect_uri,
            "grant_type":    "authorization_code",
        },
        timeout=15,
    )
    resp.raise_for_status()
    token_data = resp.json()

    access_token  = token_data["access_token"]
    refresh_token = token_data.get("refresh_token")
    expires_in    = token_data.get("expires_in", 3600)

    from datetime import timedelta, timezone
    expiry = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

    # Email olish
    google_email = None
    try:
        ui = requests.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        ).json()
        google_email = ui.get("email")
    except Exception:
        pass

    return access_token, refresh_token, expiry, google_email


def build_credentials(
    access_token: str,
    refresh_token: Optional[str],
    token_expiry: Optional[datetime],
) -> Credentials:
    """DB dagi tokenlardan Credentials obyekti yaratish"""
    creds = Credentials(
        token=access_token,
        refresh_token=refresh_token,
        token_uri=TOKEN_URI,
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        scopes=settings.google_scopes,
    )
    if token_expiry:
        creds.expiry = token_expiry
    return creds


def refresh_credentials_if_needed(creds: Credentials) -> Credentials:
    """Token muddati o'tgan bo'lsa yangilash"""
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return creds