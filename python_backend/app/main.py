import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from app.config.settings import settings
from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.api.v1.router import api_v1_router
from app.scheduling.scheduler_service import start_scheduler, shutdown_scheduler

START_TIME = time.time()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database tables and seed roles on application startup
    init_db()
    # Start APScheduler background maintenance service
    start_scheduler()
    yield
    # Graceful shutdown of scheduler
    shutdown_scheduler()

app = FastAPI(
    title="FocusStudyAgent AI Core",
    description="AI-powered mobile application focus monitoring, decision evaluation, and study redirection backend.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API V1 routes
app.include_router(api_v1_router)

@app.get("/health", tags=["System"])
def health_check():
    db_status = "UNKNOWN"
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        db_status = "HEALTHY"
    except Exception as e:
        db_status = f"ERROR: {str(e)}"

    return {
        "status": "UP",
        "service": "FocusStudyAgent-FastAPI",
        "uptime_seconds": round(time.time() - START_TIME, 2),
        "database": {
            "status": db_status,
            "engine": "SQLite"
        },
        "environment": settings.PYTHON_ENV
    }

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "error": "Internal server error occurred.",
            "detail": str(exc) if settings.DEBUG else None
        }
    )
