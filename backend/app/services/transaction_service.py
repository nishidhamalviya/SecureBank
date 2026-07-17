"""
Core banking transaction engine.

Key design principle: ATOMICITY. A transfer must either fully complete (both balances
updated, ledger row written) or fully fail (nothing changes) — there is no in-between
state where money leaves one account but doesn't arrive at another. This is enforced with:
  1. A single DB transaction wrapping balance updates + ledger insert
  2. SELECT ... FOR UPDATE row locks on both accounts, taken in a consistent order
     (lowest account_id first) to prevent deadlocks when two transfers cross each other

Fraud checks run BEFORE the balance is touched. If flagged, the transaction is written
to the ledger with status=FLAGGED and no balance change occurs — it's held for review.
"""
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.models.models import Account, Transaction, TransactionType, TransactionStatus, AuditLog
from app.ml import rules as fraud_rules
from app.ml.scorer import score_transaction

FRAUD_SCORE_REJECT_THRESHOLD = 0.85
FRAUD_SCORE_FLAG_THRESHOLD = 0.5


class InsufficientFundsError(Exception):
    pass


class AccountFrozenError(Exception):
    pass


class FraudBlockedError(Exception):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


def _lock_account(db: Session, account_id: str) -> Account:
    """SELECT FOR UPDATE — locks the row until the enclosing transaction commits/rolls back."""
    return db.query(Account).filter(Account.id == account_id).with_for_update().one()


def _log(db: Session, user_id: str | None, action: str, detail: str = ""):
    db.add(AuditLog(user_id=user_id, action=action, detail=detail))


def deposit(db: Session, account_id: str, amount_cents: int, user_id: str) -> Transaction:
    account = _lock_account(db, account_id)
    if account.is_frozen:
        raise AccountFrozenError("Account is frozen")

    account.balance_cents += amount_cents
    txn = Transaction(
        to_account_id=account.id,
        amount_cents=amount_cents,
        type=TransactionType.DEPOSIT,
        status=TransactionStatus.COMPLETED,
    )
    db.add(txn)
    _log(db, user_id, "deposit", f"+{amount_cents} to {account.account_number}")
    db.commit()
    db.refresh(txn)
    return txn


def withdraw(db: Session, account_id: str, amount_cents: int, user_id: str) -> Transaction:
    account = _lock_account(db, account_id)
    if account.is_frozen:
        raise AccountFrozenError("Account is frozen")
    if account.balance_cents < amount_cents:
        raise InsufficientFundsError("Insufficient funds")

    triggered = fraud_rules.run_all_rules(db, account, amount_cents)
    score, source = score_transaction(db, account, amount_cents, to_is_new=False)

    if any(r.severity == "high" for r in triggered) or score >= FRAUD_SCORE_REJECT_THRESHOLD:
        reason = "; ".join(r.reason for r in triggered) or f"ML fraud score {score:.2f}"
        txn = Transaction(
            from_account_id=account.id, amount_cents=amount_cents, type=TransactionType.WITHDRAWAL,
            status=TransactionStatus.REJECTED, fraud_score=score, fraud_reason=reason,
        )
        db.add(txn)
        _log(db, user_id, "withdrawal_rejected", reason)
        db.commit()
        raise FraudBlockedError(reason)

    status = TransactionStatus.COMPLETED
    reason = None
    if triggered or score >= FRAUD_SCORE_FLAG_THRESHOLD:
        status = TransactionStatus.FLAGGED
        reason = "; ".join(r.reason for r in triggered) or f"ML fraud score {score:.2f}"

    if status == TransactionStatus.COMPLETED:
        account.balance_cents -= amount_cents

    txn = Transaction(
        from_account_id=account.id, amount_cents=amount_cents, type=TransactionType.WITHDRAWAL,
        status=status, fraud_score=score, fraud_reason=reason,
    )
    db.add(txn)
    _log(db, user_id, "withdrawal", f"-{amount_cents} from {account.account_number} [{status}]")
    db.commit()
    db.refresh(txn)
    return txn


def transfer(db: Session, from_account_id: str, to_account_number: str, amount_cents: int, user_id: str) -> Transaction:
    to_account = db.query(Account).filter(Account.account_number == to_account_number).one_or_none()
    if to_account is None:
        raise ValueError("Recipient account not found")
    if to_account.id == from_account_id:
        raise ValueError("Cannot transfer to the same account")

    # Lock both rows in a consistent order (by id) to avoid deadlocks between concurrent
    # transfers that involve the same two accounts in opposite directions.
    first_id, second_id = sorted([from_account_id, to_account.id])
    locked = {aid: _lock_account(db, aid) for aid in (first_id, second_id)}
    from_account = locked[from_account_id]
    to_account = locked[to_account.id]

    if from_account.is_frozen:
        raise AccountFrozenError("Sender account is frozen")
    if from_account.balance_cents < amount_cents:
        raise InsufficientFundsError("Insufficient funds")

    is_new_recipient = (
        db.query(Transaction)
        .filter(Transaction.from_account_id == from_account.id, Transaction.to_account_id == to_account.id)
        .first()
        is None
    )

    triggered = fraud_rules.run_all_rules(db, from_account, amount_cents)
    score, source = score_transaction(db, from_account, amount_cents, to_is_new=is_new_recipient)

    if any(r.severity == "high" for r in triggered) or score >= FRAUD_SCORE_REJECT_THRESHOLD:
        reason = "; ".join(r.reason for r in triggered) or f"ML fraud score {score:.2f} ({source})"
        txn = Transaction(
            from_account_id=from_account.id, to_account_id=to_account.id, amount_cents=amount_cents,
            type=TransactionType.TRANSFER, status=TransactionStatus.REJECTED,
            fraud_score=score, fraud_reason=reason,
        )
        db.add(txn)
        _log(db, user_id, "transfer_rejected", reason)
        db.commit()
        raise FraudBlockedError(reason)

    status = TransactionStatus.COMPLETED
    reason = None
    if triggered or score >= FRAUD_SCORE_FLAG_THRESHOLD:
        status = TransactionStatus.FLAGGED
        reason = "; ".join(r.reason for r in triggered) or f"ML fraud score {score:.2f} ({source})"

    if status == TransactionStatus.COMPLETED:
        from_account.balance_cents -= amount_cents
        to_account.balance_cents += amount_cents

    txn = Transaction(
        from_account_id=from_account.id, to_account_id=to_account.id, amount_cents=amount_cents,
        type=TransactionType.TRANSFER, status=status, fraud_score=score, fraud_reason=reason,
    )
    db.add(txn)
    _log(db, user_id, "transfer", f"{amount_cents} from {from_account.account_number} to {to_account.account_number} [{status}]")
    db.commit()
    db.refresh(txn)
    return txn


def review_flagged_transaction(db: Session, txn_id: str, approve: bool, reviewer_id: str) -> Transaction:
    """Admin action: approve (complete the balance movement now) or reject a flagged transaction."""
    txn = db.query(Transaction).filter(Transaction.id == txn_id).with_for_update().one()
    if txn.status != TransactionStatus.FLAGGED:
        raise ValueError("Only flagged transactions can be reviewed")

    if approve:
        if txn.from_account_id:
            from_acc = _lock_account(db, txn.from_account_id)
            if from_acc.balance_cents < txn.amount_cents:
                raise InsufficientFundsError("Insufficient funds at time of review")
            from_acc.balance_cents -= txn.amount_cents
        if txn.to_account_id:
            to_acc = _lock_account(db, txn.to_account_id)
            to_acc.balance_cents += txn.amount_cents
        txn.status = TransactionStatus.COMPLETED
        _log(db, reviewer_id, "review_approved", txn.id)
    else:
        txn.status = TransactionStatus.REJECTED
        _log(db, reviewer_id, "review_rejected", txn.id)

    db.commit()
    db.refresh(txn)
    return txn
