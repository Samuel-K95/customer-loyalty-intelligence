"""Customer Intelligence Platform API."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.app.api import analytics, campaigns, customers
from backend.app.database.db import Base, engine, get_db
from backend.app.services.load_artifacts import sync_artifacts_to_db
from intelligence import config

app = FastAPI(
    title=config.PLATFORM_NAME,
    description=config.DISCLAIMER,
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analytics.router)
app.include_router(customers.router)
app.include_router(campaigns.router)


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)


@app.get("/")
def root():
    return {
        "platform": config.PLATFORM_NAME,
        "docs": "/docs",
        "health": "/api/v1/health",
        "tenant_default": config.TENANT_ID,
    }


@app.get("/api/v1/health")
def health():
    return {"ok": True, "platform": config.PLATFORM_NAME, "tenant_default": config.TENANT_ID}


@app.post("/api/v1/admin/sync-artifacts")
def sync(db: Session = Depends(get_db)):
    counts = sync_artifacts_to_db(db)
    return {"synced": counts, "disclaimer": config.DISCLAIMER}
