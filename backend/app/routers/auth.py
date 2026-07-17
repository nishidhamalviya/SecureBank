import random
import string

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import hash_password, verify_password, create_access_token, login_rate_limiter
from app.models.models import User, Account, AuditLog
from app.models.schemas import UserCreate, UserOut, Token, LoginRequest

router = APIRouter(prefix="/auth", tags=["auth"])


def _gen_account_number() -> str:
    return "SB" + "".join(random.choices(string.digits, k=10))


@router.post("/register", response_model=UserOut)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.flush()  # get user.id before commit

    # Every new user gets one checking account automatically
    account = Account(account_number=_gen_account_number(), owner_id=user.id, balance_cents=0)
    db.add(account)
    db.add(AuditLog(user_id=user.id, action="register", detail=f"account {account.account_number} created"))
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    if not login_rate_limiter.allow(f"{payload.email}:{client_ip}"):
        raise HTTPException(status_code=429, detail="Too many login attempts. Try again in a minute.")

    user = db.query(User).filter(User.email == payload.email).one_or_none()
    if not user or not verify_password(payload.password, user.hashed_password):
        db.add(AuditLog(user_id=user.id if user else None, action="login_failed", detail=payload.email, ip_address=client_ip))
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password")

    db.add(AuditLog(user_id=user.id, action="login_success", ip_address=client_ip))
    db.commit()

    token = create_access_token({"sub": user.id})
    return Token(access_token=token)
