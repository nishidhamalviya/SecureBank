"""
Generates a synthetic labeled transaction dataset for training the fraud detection model.

Why synthetic: real fraud datasets are highly imbalanced and sensitive; for a resume/demo
project, generating data with realistic feature distributions is the standard, defensible
approach (this mirrors how Kaggle's popular "Credit Card Fraud" dataset was PCA-anonymized
for the same privacy reasons).

Run: python -m app.ml.generate_dataset
Output: backend/data/transactions.csv
"""
import numpy as np
import pandas as pd
import os

np.random.seed(42)

N_LEGIT = 9500
N_FRAUD = 500  # ~5% fraud rate — deliberately higher than real-world (~0.1-0.2%) so the
               # model trains meaningfully fast for a demo; document this tradeoff in your README.


def generate():
    # --- Legitimate transactions ---
    legit = pd.DataFrame({
        "amount": np.round(np.random.gamma(shape=2.0, scale=1500, size=N_LEGIT), 2),
        "hour_of_day": np.random.normal(14, 4, N_LEGIT).clip(0, 23).astype(int),
        "txns_last_5min": np.random.poisson(0.3, N_LEGIT),
        "txns_last_24h": np.random.poisson(3, N_LEGIT),
        "amount_vs_avg_ratio": np.random.normal(1.0, 0.4, N_LEGIT).clip(0.1, 3),
        "is_new_recipient": np.random.binomial(1, 0.15, N_LEGIT),
        "account_age_days": np.random.exponential(400, N_LEGIT).clip(1, 3000),
        "is_fraud": 0,
    })

    # --- Fraudulent transactions: distinct, overlapping-but-shifted distributions ---
    fraud = pd.DataFrame({
        "amount": np.round(np.random.gamma(shape=2.0, scale=6000, size=N_FRAUD), 2),
        "hour_of_day": np.random.choice(
            list(range(0, 6)) + list(range(22, 24)), N_FRAUD
        ),  # skew toward odd hours
        "txns_last_5min": np.random.poisson(3.5, N_FRAUD),
        "txns_last_24h": np.random.poisson(12, N_FRAUD),
        "amount_vs_avg_ratio": np.random.normal(6.0, 2.5, N_FRAUD).clip(2, 20),
        "is_new_recipient": np.random.binomial(1, 0.85, N_FRAUD),
        "account_age_days": np.random.exponential(20, N_FRAUD).clip(0.1, 500),
        "is_fraud": 1,
    })

    df = pd.concat([legit, fraud], ignore_index=True).sample(frac=1, random_state=42).reset_index(drop=True)
    return df


if __name__ == "__main__":
    df = generate()
    out_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "transactions.csv")
    df.to_csv(out_path, index=False)
    print(f"Wrote {len(df)} rows ({df['is_fraud'].sum()} fraud) to {out_path}")
