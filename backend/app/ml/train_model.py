"""
Trains the fraud detection model on the synthetic transaction dataset.

Model choice: XGBoost — handles class imbalance well via scale_pos_weight, gives
feature importance for explainability (important for a "why was I flagged" story),
and trains fast enough to iterate on a laptop.

Evaluation: we report precision/recall/F1 and ROC-AUC — NOT accuracy, because with a
~5% fraud rate a model that predicts "not fraud" every time gets 95% accuracy while being
useless. This distinction is exactly the kind of thing to bring up in an interview.

Run: python -m app.ml.train_model
Output: backend/app/ml/fraud_model.pkl
"""
import os
import joblib
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score, confusion_matrix
from xgboost import XGBClassifier

FEATURES = [
    "amount", "hour_of_day", "txns_last_5min", "txns_last_24h",
    "amount_vs_avg_ratio", "is_new_recipient", "account_age_days",
]


def main():
    here = os.path.dirname(__file__)
    data_path = os.path.join(here, "..", "..", "data", "transactions.csv")
    if not os.path.exists(data_path):
        raise FileNotFoundError(
            f"{data_path} not found — run `python -m app.ml.generate_dataset` first."
        )

    df = pd.read_csv(data_path)
    X = df[FEATURES]
    y = df["is_fraud"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    # scale_pos_weight compensates for class imbalance (roughly n_legit / n_fraud)
    scale_pos_weight = (y_train == 0).sum() / max((y_train == 1).sum(), 1)

    model = XGBClassifier(
        n_estimators=200,
        max_depth=4,
        learning_rate=0.1,
        scale_pos_weight=scale_pos_weight,
        eval_metric="logloss",
        random_state=42,
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]

    print("=== Classification report ===")
    print(classification_report(y_test, y_pred, digits=3))
    print("=== Confusion matrix ===")
    print(confusion_matrix(y_test, y_pred))
    print(f"ROC-AUC: {roc_auc_score(y_test, y_proba):.4f}")

    print("\n=== Feature importances ===")
    for feat, imp in sorted(zip(FEATURES, model.feature_importances_), key=lambda x: -x[1]):
        print(f"  {feat:22s} {imp:.4f}")

    model_path = os.path.join(here, "fraud_model.pkl")
    joblib.dump({"model": model, "features": FEATURES}, model_path)
    print(f"\nSaved model to {model_path}")


if __name__ == "__main__":
    main()
