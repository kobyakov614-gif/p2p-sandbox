from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from sqlalchemy import String, Boolean, Integer, Numeric, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .core import Base

def now():
    return datetime.now(timezone.utc)

USD = Numeric(18, 2)
SBX = Numeric(18, 4)

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(10), default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    account: Mapped["Account"] = relationship(uselist=False, lazy="selectin", cascade="all, delete-orphan")

class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    usd: Mapped[Decimal] = mapped_column(USD, default=0)
    usd_locked: Mapped[Decimal] = mapped_column(USD, default=0)
    asset: Mapped[Decimal] = mapped_column(SBX, default=0)
    asset_locked: Mapped[Decimal] = mapped_column(SBX, default=0)

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    side: Mapped[str] = mapped_column(String(4))
    amount: Mapped[Decimal] = mapped_column(SBX)
    price: Mapped[Decimal] = mapped_column(USD)
    total: Mapped[Decimal] = mapped_column(USD)
    status: Mapped[str] = mapped_column(String(10), default="open", index=True)
    taker_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    user: Mapped["User"] = relationship(foreign_keys=[user_id], lazy="selectin")

    @property
    def user_email(self):
        return self.user.email

class Txn(Base):
    __tablename__ = "transactions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    usd: Mapped[Decimal] = mapped_column(USD, default=0)
    asset: Mapped[Decimal] = mapped_column(SBX, default=0)
    note: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    user: Mapped["User"] = relationship(lazy="selectin")

    @property
    def user_email(self):
        return self.user.email
