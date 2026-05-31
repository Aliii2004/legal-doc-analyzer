from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import Optional


class Settings(BaseSettings):
    # Telegram
    telegram_bot_token: str

    # Google OAuth2
    google_client_id: str
    google_client_secret: str
    google_redirect_uri: str = "http://localhost:8000/oauth/callback"

    # Gemini AI
    gemini_api_key: str

    # Database
    database_url: str

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # App
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    secret_key: str
    debug: bool = False

    # Google OAuth scopes
    google_scopes: list[str] = [
        "https://www.googleapis.com/auth/drive.file",
        "openid",
        "https://www.googleapis.com/auth/userinfo.email",
    ]

    # AI Model
    gemini_model: str = "gemini-1.5-pro"
    gemini_max_tokens: int = 8192

    # File limits
    max_file_size_mb: int = 20
    max_files_per_session: int = 20

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
