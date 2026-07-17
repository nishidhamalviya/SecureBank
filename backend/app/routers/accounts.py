from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.models import User, Account
from app.models.schemas import AccountOut

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("/me", response_model=list[AccountOut])
def my_accounts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Account).filter(Account.owner_id == user.id).all()


@router.get("/{account_id}", response_model=AccountOut)
def get_account(account_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    account = db.query(Account).filter(Account.id == account_id).one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    if account.owner_id != user.id and not user.is_admin:
        raise HTTPException(status_code=403, detail="Not your account")
    return account
