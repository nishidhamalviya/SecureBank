"""
Core database models for SecureBank.

Design notes:
- Balance is stored as an integer in paise/cents to avoid floating point rounding errors
  in financial calculations.
- Every transaction is immutable once created (append-only ledger pattern) — we never
  UPDATE a transaction's amount, we only ever INSERT new ones. This is how real banking
  ledgers work and it's a strong talking point in interviews.
- Account balance is derived from the ledger, not stored as a mutable field that can
  drift out of sync (though we cache it on the Account row for read performance,
  updated only inside the atomic transfer transaction).
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Column, String, Integer, BigInteger, DateTime, ForeignKey, Enum, Boolean, Float, Text
)
from sqlalchemy.orm import relationship

from app.core.database import Base


def gen_uuid():
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=gen_uuid)
    full_name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    accounts = relationship("Account", back_populates="owner")


class Account(Base):
    __tablename__ = "accounts"

    id = Column(String, primary_key=True, default=gen_uuid)
    account_number = Column(String, unique=True, index=True, nullable=False)
    owner_id = Column(String, ForeignKey("users.id"), nullable=False)
    balance_cents = Column(BigInteger, default=0, nullable=False)  # cached derived balance
    daily_limit_cents = Column(BigInteger, default=10_000_00)  # default 10,000.00 units
    is_frozen = Column(Boolean, default=False)  # auto-frozen when fraud is confirmed
    created_at = Column(DateTime, default=datetime.utcnow)

    owner = relationship("User", back_populates="accounts")


class TransactionType(str, enum.Enum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    TRANSFER = "transfer"


class TransactionStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FLAGGED = "flagged"          # held for review by fraud engine
    REJECTED = "rejected"


class Transaction(Base):
    """
    Append-only ledger entry. Never mutate amount/from/to after creation —
    only status may transition (pending -> completed/flagged/rejected).
    """
    __tablename__ = "transactions"

    id = Column(String, primary_key=True, default=gen_uuid)
    from_account_id = Column(String, ForeignKey("accounts.id"), nullable=True)  # null for deposits
    to_account_id = Column(String, ForeignKey("accounts.id"), nullable=True)    # null for withdrawals
    amount_cents = Column(BigInteger, nullable=False)
    type = Column(Enum(TransactionType), nullable=False)
    status = Column(Enum(TransactionStatus), default=TransactionStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    # fields used by fraud model / rules, kept on the ledger row for auditability
    fraud_score = Column(Float, nullable=True)     # ML model output, 0-1
    fraud_reason = Column(Text, nullable=True)      # human-readable reason if flagged


class AuditLog(Base):
    """Immutable audit trail for every security-relevant event."""
    __tablename__ = "audit_logs"

    id = Column(String, primary_key=True, default=gen_uuid)
    user_id = Column(String, ForeignKey("users.id"), nullable=True)
    action = Column(String, nullable=False)   # e.g. "login_success", "login_failed", "transfer", "account_frozen"
    detail = Column(Text, nullable=True)
    ip_address = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
