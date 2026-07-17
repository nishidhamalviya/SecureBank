# SecureBank — AI-Powered Banking Platform with Fraud Detection

A banking system built around two things most "bank management" student projects skip:
1. An **atomic transaction engine** (row-locking, deadlock-safe transfers, append-only ledger)
2. A **hybrid rule + ML fraud detection layer** that scores every transaction in real time

## Architecture

```
securebank/
├── backend/                 FastAPI + SQLAlchemy + XGBoost
│   ├── app/
│   │   ├── core/             DB config, JWT auth, password hashing, rate limiting
│   │   ├── models/           SQLAlchemy models + Pydantic schemas
│   │   ├── routers/          auth, accounts, transactions (incl. admin review queue)
│   │   ├── services/         transaction_service.py — the atomic transfer engine
│   │   └── ml/                rules.py (deterministic checks) + scorer.py/train_model.py (XGBoost)
│   └── requirements.txt
└── frontend/                 Next.js + Tailwind
    └── app/                   login, register, dashboard, transfer, admin review queue
```

### How a transaction is protected

Every withdrawal/transfer goes through two layers before money moves:

1. **Rule engine** (`app/ml/rules.py`) — deterministic, explainable checks:
   daily limit, transaction velocity (rapid-fire detection), unusually large amount
   relative to account history, frozen-account check.
2. **ML model** (`app/ml/scorer.py`) — an XGBoost classifier trained on transaction
   features (amount, time of day, recent transaction count, amount-vs-average ratio,
   new recipient flag, account age) outputs a fraud probability 0–1.

Outcome:
- High-severity rule trigger OR fraud score ≥ 0.85 → **rejected immediately**, balance untouched
- Any rule trigger OR fraud score ≥ 0.5 → **flagged**, held in an admin review queue (balance untouched until approved)
- Otherwise → **completed**, balances updated atomically

All balance changes happen inside a single DB transaction with `SELECT ... FOR UPDATE`
row locks taken in a consistent order across both accounts — this is what prevents
double-spending and deadlocks when two transfers between the same accounts happen
concurrently.

## Setup

### 1. Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Generate the synthetic training data and train the fraud model:

```bash
python -m app.ml.generate_dataset
python -m app.ml.train_model
```

This prints a classification report (precision/recall/F1) and ROC-AUC — worth screenshotting
for your resume/report, since it demonstrates you evaluated the model properly instead of
just reporting accuracy on an imbalanced dataset.

Run the API:

```bash
uvicorn app.main:app --reload --port 8000
```

API docs (interactive): **http://localhost:8000/docs**

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

App: **http://localhost:3000**

### 3. Try it out

1. Go to `/register`, create an account, then `/login`.
2. On `/dashboard`, deposit money into your account.
3. Go to `/transfer` and send money to another account number (register a second user
   to get a second account number to transfer to).
4. To see the fraud queue in action: make several rapid transfers, or one transfer that's
   much larger than your usual amounts — it'll come back `flagged` instead of `completed`.
5. Promote yourself to admin to review flagged transactions:
   ```bash
   cd backend
   python -m app.make_admin your@email.com
   ```
   Then visit `/admin` while logged in as that user.

## Switching to PostgreSQL

By default the backend uses SQLite (`securebank.db`) so it runs with zero setup. For a
more "production-grade" resume story, point it at Postgres instead:

```bash
export DATABASE_URL="postgresql://user:password@localhost:5432/securebank"
```

## Design notes worth mentioning in interviews

- **Money stored in cents (`balance_cents`, `amount_cents`)**, never floats — avoids
  classic floating-point rounding bugs in financial math.
- **Append-only ledger**: transactions are never updated after creation, only their
  `status` transitions (pending → completed/flagged/rejected). This mirrors how real
  banking ledgers work and makes the whole system auditable.
- **Class imbalance handling**: the fraud model uses `scale_pos_weight` and is evaluated
  on precision/recall/ROC-AUC, not accuracy — a 5%-fraud dataset makes accuracy a
  misleading metric.
- **Defense in depth**: rules run independently of the ML model so the system doesn't
  fail open if the model is wrong, missing, or not yet trained (see the heuristic
  fallback in `scorer.py`).
- **Rate limiting** on login and transactions, JWT auth with bcrypt password hashing,
  and a full audit log (`AuditLog` table) of every security-relevant action.

## Known simplifications (be upfront about these if asked)

- Fraud training data is synthetic, not real transaction data (real fraud data is
  extremely sensitive and not available for a student project — this is standard practice).
- Rate limiter is in-memory (fine for one server instance/demo; would move to Redis for
  multi-instance production deployment).
- No email verification / password reset flow — out of scope for the core banking engine.
