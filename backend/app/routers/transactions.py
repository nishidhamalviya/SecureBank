from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_admin
from app.core.security import transaction_rate_limiter
from app.models.models import User, Account, Transaction, TransactionStatus
from app.models.schemas import DepositRequest, WithdrawRequest, TransferRequest, TransactionOut
from app.services import transaction_service as svc

router = APIRouter(prefix="/transactions", tags=["transactions"])


def _own_account_or_403(db: Session, account_id: str, user: User) -> Account:
    account = db.query(Account).filter(Account.id == account_id).one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    if account.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your account")
    return account


@router.post("/deposit", response_model=TransactionOut)
def deposit(payload: DepositRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _own_account_or_403(db, payload.account_id, user)
    return svc.deposit(db, payload.account_id, payload.amount_cents, user.id)


@router.post("/withdraw", response_model=TransactionOut)
def withdraw(payload: WithdrawRequest, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not transaction_rate_limiter.allow(user.id):
        raise HTTPException(status_code=429, detail="Too many transactions. Slow down.")
    _own_account_or_403(db, payload.account_id, user)
    try:
        return svc.withdraw(db, payload.account_id, payload.amount_cents, user.id)
    except svc.InsufficientFundsError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except svc.AccountFrozenError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except svc.FraudBlockedError as e:
        raise HTTPException(status_code=403, detail=f"Transaction blocked: {e.reason}")


@router.post("/transfer", response_model=TransactionOut)
def transfer(payload: TransferRequest, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not transaction_rate_limiter.allow(user.id):
        raise HTTPException(status_code=429, detail="Too many transactions. Slow down.")
    _own_account_or_403(db, payload.from_account_id, user)
    try:
        return svc.transfer(db, payload.from_account_id, payload.to_account_number, payload.amount_cents, user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except svc.InsufficientFundsError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except svc.AccountFrozenError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except svc.FraudBlockedError as e:
        raise HTTPException(status_code=403, detail=f"Transaction blocked: {e.reason}")


@router.get("/history/{account_id}", response_model=list[TransactionOut])
def history(account_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _own_account_or_403(db, account_id, user)
    return (
        db.query(Transaction)
        .filter((Transaction.from_account_id == account_id) | (Transaction.to_account_id == account_id))
        .order_by(Transaction.created_at.desc())
        .limit(100)
        .all()
    )


# ---------- Admin: fraud review queue ----------

@router.get("/admin/flagged", response_model=list[TransactionOut])
def flagged_queue(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    return (
        db.query(Transaction)
        .filter(Transaction.status == TransactionStatus.FLAGGED)
        .order_by(Transaction.created_at.desc())
        .all()
    )


@router.post("/admin/review/{txn_id}", response_model=TransactionOut)
def review(txn_id: str, approve: bool, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    try:
        return svc.review_flagged_transaction(db, txn_id, approve, admin.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except svc.InsufficientFundsError as e:
        raise HTTPException(status_code=400, detail=str(e))
