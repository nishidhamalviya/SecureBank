from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.database import Base, engine
from app.routers import auth, accounts, transactions

# Create tables on startup (fine for demo/dev; use Alembic migrations in real production)
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="SecureBank API",
    description="A banking backend with an atomic transaction engine and hybrid "
                 "rule+ML fraud detection layer.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(transactions.router)


@app.get("/")
def root():
    return {"status": "ok", "service": "SecureBank API"}


@app.get("/health")
def health():
    return {"status": "healthy"}
