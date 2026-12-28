from datetime import datetime
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base

# SQLite 需要 Integer 主键才能自增，MySQL 保持 BigInteger
IDType = BigInteger().with_variant(Integer, "sqlite")


class User(Base):
    __tablename__ = "users"

    id = Column(IDType, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    nickname = Column(String(80), nullable=False, default="")
    email = Column(String(120), nullable=False, default="")
    department = Column(String(80), nullable=False, default="默认团队")
    role = Column(String(16), nullable=False, default="user")  # admin / user
    bio = Column(String(255), nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)

    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    documents = relationship("Document", back_populates="owner", cascade="all, delete-orphan")


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(IDType, primary_key=True, autoincrement=True)
    session_id = Column(String(128), unique=True, nullable=False, index=True)
    user_id = Column(IDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    ip_address = Column(String(64), nullable=False, default="")
    user_agent = Column(String(255), nullable=False, default="")
    protocol = Column(String(16), nullable=False, default="http")
    expires_at = Column(DateTime, nullable=False)
    revoked = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

    user = relationship("User", back_populates="sessions")


class Document(Base):
    __tablename__ = "documents"

    id = Column(IDType, primary_key=True, autoincrement=True)
    owner_id = Column(IDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    category = Column(String(60), nullable=False, default="未分类", index=True)
    tags = Column(String(200), nullable=False, default="")
    content = Column(Text, nullable=False, default="")
    custom_attributes = Column(JSON, nullable=True)
    original_filename = Column(String(255), nullable=False, default="")
    is_public = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)

    owner = relationship("User", back_populates="documents")


class OperationLog(Base):
    __tablename__ = "operation_logs"

    id = Column(IDType, primary_key=True, autoincrement=True)
    user_id = Column(IDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    username = Column(String(50), nullable=False, default="anonymous")
    action = Column(String(64), nullable=False)
    method = Column(String(12), nullable=False, default="")
    uri = Column(String(255), nullable=False, default="")
    protocol = Column(String(16), nullable=False, default="http")
    ip_address = Column(String(64), nullable=False, default="")
    status_code = Column(Integer, nullable=False, default=200)
    detail = Column(String(500), nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=datetime.now, index=True)
