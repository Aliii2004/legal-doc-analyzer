import io
import os
from typing import Optional, Tuple
from datetime import datetime

from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload
from google.oauth2.credentials import Credentials

from services.google_auth import build_credentials, refresh_credentials_if_needed


FOLDER_NAME = "Legal Doc Analyzer"
MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _get_drive_service(
    access_token: str,
    refresh_token: Optional[str],
    token_expiry,
):
    """Drive API service yaratish"""
    creds = build_credentials(access_token, refresh_token, token_expiry)
    creds = refresh_credentials_if_needed(creds)
    service = build("drive", "v3", credentials=creds)
    return service, creds


def get_or_create_folder(service, folder_name: str = FOLDER_NAME) -> str:
    """'Legal Doc Analyzer' papkasini topish yoki yaratish"""
    query = (
        f"name='{folder_name}' and mimeType='application/vnd.google-apps.folder' "
        f"and trashed=false"
    )
    results = service.files().list(q=query, fields="files(id, name)").execute()
    files = results.get("files", [])

    if files:
        return files[0]["id"]

    # Papka yaratish
    folder_metadata = {
        "name": folder_name,
        "mimeType": "application/vnd.google-apps.folder",
    }
    folder = service.files().create(body=folder_metadata, fields="id").execute()
    return folder["id"]


def upload_docx_to_drive(
    access_token: str,
    refresh_token: Optional[str],
    token_expiry,
    file_bytes: bytes,
    filename: str,
) -> Tuple[str, str, Optional[str]]:
    """
    DOCX faylni Google Drive'ga yuklash.
    Returns: (file_id, web_view_link, new_access_token_if_refreshed)
    """
    service, creds = _get_drive_service(access_token, refresh_token, token_expiry)

    # Papka ID olish
    folder_id = get_or_create_folder(service)

    # Fayl metadata
    file_metadata = {
        "name": filename,
        "parents": [folder_id],
        "mimeType": MIME_DOCX,
    }

    # Upload
    media = MediaIoBaseUpload(
        io.BytesIO(file_bytes),
        mimetype=MIME_DOCX,
        resumable=True,
    )

    uploaded = (
        service.files()
        .create(body=file_metadata, media_body=media, fields="id, webViewLink")
        .execute()
    )

    file_id = uploaded.get("id")
    web_view_link = uploaded.get("webViewLink")

    # Yangilangan token (agar refresh bo'lgan bo'lsa)
    new_access_token = creds.token if creds.token != access_token else None

    return file_id, web_view_link, new_access_token
