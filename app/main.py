import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

from app.config import settings
from app.database import db_manager, get_db
from app.api.routes import router as clinical_router
from app.api.evaluation_routes import eval_router
from app.api.auth_routes import router as auth_router
from app.api.observability_routes import router as otel_router
from app.api.sse_routes import router as sse_router
from app.evaluation.evaluator import system_evaluator
from app.auth.security import seed_default_users

# Configure structured logging
logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("clinical_discharge.main")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize Database (PostgreSQL / SQLite fallback)
    logger.info("Starting Clinical Multi-Agent Discharge System...")
    db_manager.initialize()
    logger.info(f"Database initialized: {db_manager.active_db_type}")

    # Pre-seed benchmark cases and default clinical users
    try:
        session = db_manager.get_session()
        system_evaluator.seed_benchmark_cases(session)
        seed_default_users(session)
        session.close()
        logger.info("Synthetic benchmark cases and clinical RBAC users verified and pre-seeded.")
    except Exception as e:
        logger.warning(f"Note on initial seeding: {e}")

    yield

    # Shutdown
    if db_manager.engine:
        db_manager.engine.dispose()
        logger.info("Database engine connections closed.")

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Multi-Agent System for Clinical Discharge Summary, Medication Reconciliation, and Follow-Up Planning",
    lifespan=lifespan
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(auth_router)
app.include_router(otel_router)
app.include_router(sse_router)
app.include_router(clinical_router)
app.include_router(eval_router)

# Mount Static UI Files
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/", include_in_schema=False)
def serve_index():
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Clinical Multi-Agent System API Running", "docs": "/docs"}
