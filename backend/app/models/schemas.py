"""Pydantic schemas — request/response validation layer, kept separate from ORM models."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


# ---------- Auth ----------
class UserCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str = Field(min_length=8)


class UserOut(BaseModel):
    id: str
    full_name: str
    email: EmailStr
    created_at: datetime

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# ---------- Accounts ----------
class AccountOut(BaseModel):
    id: str
    account_number: str
    balance_cents: int
    daily_limit_cents: int
    is_frozen: bool

    class Config:
        from_attributes = True


# ---------- Transactions ----------
class DepositRequest(BaseModel):
    account_id: str
    amount_cents: int = Field(gt=0)


class WithdrawRequest(BaseModel):
    account_id: str
    amount_cents: int = Field(gt=0)


class TransferRequest(BaseModel):
    from_account_id: str
    to_account_number: str
    amount_cents: int = Field(gt=0)


class TransactionOut(BaseModel):
    id: str
    from_account_id: Optional[str]
    to_account_id: Optional[str]
    amount_cents: int
    type: str
    status: str
    fraud_score: Optional[float]
    fraud_reason: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
