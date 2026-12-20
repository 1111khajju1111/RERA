"""RERA AUDITOR AI — FastAPI Application Entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.ai_and_corrections import (
    activity_router,
    analytics_router,
    chat_router,
    corrections_router,
)
from app.api.auth import router as auth_router
from app.api.auth import users_router
from app.api.compliance import compliance_router, rag_router, regulations_router, rules_router
from app.api.demo import demo_router
from app.api.drawings import (
    cad_router,
    drawings_router,
    extraction_router,
    objects_router,
    uploads_router,
)
from app.api.gis_and_reports import (
    disasters_router,
    maps_router,
    reports_router,
    vastu_router,
)
from app.api.jurisdictions import jurisdictions_router
from app.api.evaluation import evaluation_router
from app.api.rule_studio import rule_studio_router
from app.api.reviews import reviews_router
from app.api.projects import buildings_router
from app.api.projects import router as projects_router
from app.compliance.seed_rules import seed_initial_compliance_data
from app.core.config import get_settings
from app.core.rate_limit import RateLimitMiddleware
from app.core.database import SessionLocal, detect_pgvector_support, engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("rera_auditor")



@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    warnings = settings.validate_startup()
    for w in warnings:
        logger.warning("Startup Config Notice: %s", w)

    try:
        detect_pgvector_support()
        db = SessionLocal()
        try:
            seed_initial_compliance_data(db)
        finally:
            db.close()
    except Exception as exc:
        logger.error("Database startup initialization failed: %s", exc)

    yield


settings = get_settings()

app = FastAPI(
    title="RERA AUDITOR AI API",
    description="Intelligent Framework for Automated Building Compliance Checking Using CAD/BIM Models",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    RateLimitMiddleware,
    enabled=settings.rate_limit_enabled,
    default_per_minute=settings.rate_limit_per_minute,
    auth_per_minute=settings.rate_limit_auth_per_minute,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def safe_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please check server logs."},
    )


@app.get("/health", tags=["Health"])
def health_check():
    """Health endpoint for Render, Docker, and UptimeRobot monitoring."""
    db_ok = False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "service": settings.app_name,
        "database_connected": db_ok,
        "pgvector_supported": detect_pgvector_support(),
        "groq_configured": bool(settings.groq_api_key),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


app.include_router(auth_router)
app.include_router(users_router)
app.include_router(projects_router)
app.include_router(demo_router)
app.include_router(buildings_router)
app.include_router(uploads_router)
app.include_router(drawings_router)
app.include_router(cad_router)
app.include_router(extraction_router)
app.include_router(objects_router)
app.include_router(reviews_router)
app.include_router(compliance_router)
app.include_router(rules_router)
app.include_router(regulations_router)
app.include_router(rag_router)
app.include_router(chat_router)
app.include_router(corrections_router)
app.include_router(maps_router)
app.include_router(disasters_router)
app.include_router(vastu_router)
app.include_router(reports_router)
app.include_router(analytics_router)
app.include_router(activity_router)
app.include_router(jurisdictions_router)
app.include_router(evaluation_router)
app.include_router(rule_studio_router)
