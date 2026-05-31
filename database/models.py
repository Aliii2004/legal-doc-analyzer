from sqlalchemy import (
    Column, Integer, BigInteger, String, Text,
    DateTime, Boolean, ForeignKey, Enum as SAEnum
)
from sqlalchemy.orm import DeclarativeBase, relationship
from sqlalchemy.sql import func
import enum


class Base(DeclarativeBase):
    pass


class DocumentStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class SessionStatus(str, enum.Enum):
    COLLECTING = "collecting"
    ANALYZING = "analyzing"
    COMPLETED = "completed"
    FAILED = "failed"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(BigInteger, unique=True, nullable=False, index=True)
    telegram_username = Column(String(255), nullable=True)
    telegram_full_name = Column(String(500), nullable=True)

    # Google OAuth
    google_email = Column(String(255), nullable=True)
    google_access_token = Column(Text, nullable=True)
    google_refresh_token = Column(Text, nullable=True)
    google_token_expiry = Column(DateTime(timezone=True), nullable=True)
    is_drive_connected = Column(Boolean, default=False)

    # Preferred language for reports
    report_language = Column(String(10), default="auto")  # auto, uz, ru, en

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    sessions = relationship("AnalysisSession", back_populates="user")


class AnalysisSession(Base):
    """Bir batch tahlil sessiyasi — user bir necha fayl yuboradi"""
    __tablename__ = "analysis_sessions"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(SAEnum(SessionStatus), default=SessionStatus.COLLECTING)

    # Result
    result_drive_url = Column(String(500), nullable=True)
    result_drive_file_id = Column(String(255), nullable=True)
    result_filename = Column(String(500), nullable=True)
    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="sessions")
    documents = relationship("Document", back_populates="session")


class Document(Base):
    """Har bir yuborilgan hujjat"""
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("analysis_sessions.id"), nullable=False)

    # File info
    telegram_file_id = Column(String(500), nullable=False)
    original_filename = Column(String(500), nullable=False)
    file_type = Column(String(10), nullable=False)  # pdf, docx
    file_size = Column(Integer, nullable=True)

    # Processing
    status = Column(SAEnum(DocumentStatus), default=DocumentStatus.PENDING)
    detected_language = Column(String(10), nullable=True)
    parsed_text = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)

    # Order in session
    order_index = Column(Integer, default=0)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    session = relationship("AnalysisSession", back_populates="documents")
