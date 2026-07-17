"""
Loads the trained fraud model and scores live transactions in real time.

If the model file doesn't exist yet (fresh clone, model not trained), we fall back to a
conservative heuristic score so the API still runs end-to-end without requiring training
first — useful for demos. This fallback is logged clearly so it's never mistaken for the
real model's output.
"""
import os
import joblib
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.models.models import Transaction, Account, TransactionStatus

MODEL_PATH = os.path.join(os.path.dirname(__file__), "fraud_model.pkl")

_model_bundle = None
_model_loaded_from_disk = False


def _load_model():
    global _model_bundle, _model_loaded_from_disk
    if _model_bundle is None and os.path.exists(MODEL_PATH):
        _model_bundle = joblib.load(MODEL_PATH)
        _model_loaded_from_disk = True
    return _model_bundle


def _build_features(db: Session, account: Account, amount_cents: int, to_is_new: bool) -> dict:
    since_5min = datetime.utcnow() - timedelta(minutes=5)
    since_24h = datetime.utcnow() - timedelta(hours=24)

    txns_5min = db.query(Transaction).filter(
        Transaction.from_account_id == account.id, Transaction.created_at >= since_5min
    ).count()
    txns_24h = db.query(Transaction).filter(
        Transaction.from_account_id == account.id, Transaction.created_at >= since_24h
    ).count()

    past_amounts = db.query(Transaction.amount_cents).filter(
        Transaction.from_account_id == account.id,
        Transaction.status == TransactionStatus.COMPLETED,
    ).limit(50).all()
    avg = (sum(a[0] for a in past_amounts) / len(past_amounts)) if past_amounts else amount_cents
    ratio = amount_cents / avg if avg > 0 else 1.0

    account_age_days = max((datetime.utcnow() - account.created_at).days, 0.1)

    return {
        "amount": amount_cents / 100,
        "hour_of_day": datetime.utcnow().hour,
        "txns_last_5min": txns_5min,
        "txns_last_24h": txns_24h,
        "amount_vs_avg_ratio": ratio,
        "is_new_recipient": int(to_is_new),
        "account_age_days": account_age_days,
    }


def score_transaction(db: Session, account: Account, amount_cents: int, to_is_new: bool = False) -> tuple[float, str]:
    """Returns (fraud_score 0-1, source_label)."""
    bundle = _load_model()
    features = _build_features(db, account, amount_cents, to_is_new)

    if bundle is not None:
        import pandas as pd
        X = pd.DataFrame([features])[bundle["features"]]
        score = float(bundle["model"].predict_proba(X)[0][1])
        return score, "xgboost_model"

    # Fallback heuristic (used only if fraud_model.pkl hasn't been trained yet)
    score = 0.0
    if features["amount_vs_avg_ratio"] > 5:
        score += 0.4
    if features["txns_last_5min"] >= 4:
        score += 0.3
    if features["hour_of_day"] < 6 or features["hour_of_day"] >= 22:
        score += 0.15
    if features["is_new_recipient"]:
        score += 0.15
    return min(score, 1.0), "heuristic_fallback"
