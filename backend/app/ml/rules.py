"""
Rule-based fraud detection layer — the first line of defense, evaluated BEFORE
the ML model. Real fraud systems always layer deterministic rules under a model:
rules are auditable, explainable, and catch obvious cases the model might miss
on cold-start (e.g. a brand new account with no transaction history yet).
"""
from datetime import datetime, timedelta
from dataclasses import dataclass
from sqlalchemy.orm import Session

from app.models.models import Transaction, Account, TransactionStatus


@dataclass
class RuleResult:
    triggered: bool
    reason: str = ""
    severity: str = "low"  # low | medium | high -> high auto-rejects


def check_daily_limit(db: Session, account: Account, amount_cents: int) -> RuleResult:
    """Sum of today's completed outgoing transactions + this one must not exceed daily_limit_cents."""
    since = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    today_total = (
        db.query(Transaction)
        .filter(
            Transaction.from_account_id == account.id,
            Transaction.created_at >= since,
            Transaction.status == TransactionStatus.COMPLETED,
        )
        .with_entities(Transaction.amount_cents)
        .all()
    )
    spent = sum(t[0] for t in today_total)
    if spent + amount_cents > account.daily_limit_cents:
        return RuleResult(True, f"Daily limit exceeded ({(spent+amount_cents)/100:.2f} > {account.daily_limit_cents/100:.2f})", "high")
    return RuleResult(False)


def check_velocity(db: Session, account: Account, window_minutes: int = 5, max_txns: int = 4) -> RuleResult:
    """Flags rapid-fire transactions — a classic fraud/bot signature."""
    since = datetime.utcnow() - timedelta(minutes=window_minutes)
    count = (
        db.query(Transaction)
        .filter(Transaction.from_account_id == account.id, Transaction.created_at >= since)
        .count()
    )
    if count >= max_txns:
        return RuleResult(True, f"{count} transactions in last {window_minutes} min (velocity check)", "medium")
    return RuleResult(False)


def check_large_relative_amount(db: Session, account: Account, amount_cents: int, multiplier: float = 5.0) -> RuleResult:
    """Flags a transaction that is unusually large relative to the account's historical average."""
    past = (
        db.query(Transaction)
        .filter(Transaction.from_account_id == account.id, Transaction.status == TransactionStatus.COMPLETED)
        .with_entities(Transaction.amount_cents)
        .limit(50)
        .all()
    )
    if len(past) < 3:
        return RuleResult(False)  # not enough history to judge — let ML/manual review decide
    avg = sum(t[0] for t in past) / len(past)
    if avg > 0 and amount_cents > avg * multiplier:
        return RuleResult(True, f"Amount is {amount_cents/avg:.1f}x the account's average transaction", "medium")
    return RuleResult(False)


def check_frozen(account: Account) -> RuleResult:
    if account.is_frozen:
        return RuleResult(True, "Account is frozen", "high")
    return RuleResult(False)


def run_all_rules(db: Session, account: Account, amount_cents: int) -> list[RuleResult]:
    """Run every rule and return only the ones that triggered."""
    checks = [
        check_frozen(account),
        check_daily_limit(db, account, amount_cents),
        check_velocity(db, account),
        check_large_relative_amount(db, account, amount_cents),
    ]
    return [c for c in checks if c.triggered]
