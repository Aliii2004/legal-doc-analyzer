from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
from datetime import datetime, timezone
from typing import Optional, List

from database.models import User, AnalysisSession, Document, SessionStatus, DocumentStatus


# ─── USER ───────────────────────────────────────────────────────────────────

async def get_user_by_telegram_id(db: AsyncSession, telegram_id: int) -> Optional[User]:
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    return result.scalar_one_or_none()


async def create_user(
    db: AsyncSession,
    telegram_id: int,
    username: Optional[str] = None,
    full_name: Optional[str] = None,
) -> User:
    user = User(
        telegram_id=telegram_id,
        telegram_username=username,
        telegram_full_name=full_name,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def get_or_create_user(
    db: AsyncSession,
    telegram_id: int,
    username: Optional[str] = None,
    full_name: Optional[str] = None,
) -> User:
    user = await get_user_by_telegram_id(db, telegram_id)
    if not user:
        user = await create_user(db, telegram_id, username, full_name)
    return user


async def update_user_google_tokens(
    db: AsyncSession,
    user_id: int,
    access_token: str,
    refresh_token: Optional[str],
    token_expiry: Optional[datetime],
    google_email: Optional[str],
) -> None:
    await db.execute(
        update(User)
        .where(User.id == user_id)
        .values(
            google_access_token=access_token,
            google_refresh_token=refresh_token,
            google_token_expiry=token_expiry,
            google_email=google_email,
            is_drive_connected=True,
        )
    )
    await db.commit()


async def update_user_language(db: AsyncSession, user_id: int, language: str) -> None:
    await db.execute(
        update(User).where(User.id == user_id).values(report_language=language)
    )
    await db.commit()


# ─── SESSION ─────────────────────────────────────────────────────────────────

async def create_session(db: AsyncSession, user_id: int) -> AnalysisSession:
    session = AnalysisSession(user_id=user_id)
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


async def get_active_session(db: AsyncSession, user_id: int) -> Optional[AnalysisSession]:
    """User ning hozirgi fayl yig'ish sessiyasini topish"""
    result = await db.execute(
        select(AnalysisSession)
        .where(
            AnalysisSession.user_id == user_id,
            AnalysisSession.status == SessionStatus.COLLECTING,
        )
        .order_by(AnalysisSession.created_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def get_session_with_docs(db: AsyncSession, session_id: int) -> Optional[AnalysisSession]:
    result = await db.execute(
        select(AnalysisSession)
        .options(selectinload(AnalysisSession.documents), selectinload(AnalysisSession.user))
        .where(AnalysisSession.id == session_id)
    )
    return result.scalar_one_or_none()


async def update_session_status(
    db: AsyncSession,
    session_id: int,
    status: SessionStatus,
    **kwargs,
) -> None:
    values = {"status": status, **kwargs}
    if status in (SessionStatus.COMPLETED, SessionStatus.FAILED):
        values["completed_at"] = datetime.now(timezone.utc)
    await db.execute(
        update(AnalysisSession).where(AnalysisSession.id == session_id).values(**values)
    )
    await db.commit()


# ─── DOCUMENT ────────────────────────────────────────────────────────────────

async def add_document_to_session(
    db: AsyncSession,
    session_id: int,
    telegram_file_id: str,
    filename: str,
    file_type: str,
    file_size: Optional[int],
    order_index: int,
) -> Document:
    doc = Document(
        session_id=session_id,
        telegram_file_id=telegram_file_id,
        original_filename=filename,
        file_type=file_type,
        file_size=file_size,
        order_index=order_index,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return doc


async def update_document_status(
    db: AsyncSession,
    doc_id: int,
    status: DocumentStatus,
    **kwargs,
) -> None:
    await db.execute(
        update(Document).where(Document.id == doc_id).values(status=status, **kwargs)
    )
    await db.commit()


async def get_session_documents(db: AsyncSession, session_id: int) -> List[Document]:
    result = await db.execute(
        select(Document)
        .where(Document.session_id == session_id)
        .order_by(Document.order_index)
    )
    return list(result.scalars().all())
