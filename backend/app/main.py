"""
DockerForge — FastAPI Application
Main entry point with CORS, rate limiting, and lifespan management.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import get_settings
from app.routes.forge import router as forge_router, limiter
from app.services.job_manager import job_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""
    # Startup
    print("🐳 DockerForge backend starting...")
    yield
    # Shutdown — cleanup old jobs
    print("🧹 Cleaning up...")
    await job_manager.cleanup_old_jobs()


app = FastAPI(
    title="DockerForge API",
    description=(
        "AI-Powered Dockerfile Generator. Accepts a GitHub URL, "
        "analyzes the project, generates an optimized Dockerfile, "
        "builds and validates it with automatic retry logic."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# --- Rate Limiter ---
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# --- CORS ---
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.FRONTEND_URL,
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://frontend:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Routes ---
app.include_router(forge_router)


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "service": "DockerForge API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
async def health():
    """Health check for Docker."""
    return {"status": "healthy"}
