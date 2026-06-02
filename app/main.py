
"""
app/main.py
-----------
FastAPI application entry point.

Responsibilities:
  - Create and configure the FastAPI application instance
  - Register the versioned API router at /api/v1
  - Add global exception handlers
  - Configure startup / shutdown lifecycle events

Run locally:
    uvicorn app.main:app --reload

Run in production:
    uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.core.config import get_settings

settings = get_settings()


# ── Lifespan (startup / shutdown) ──────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup and shutdown lifecycle handler.

    Startup:  initialise shared resources (Redis pool, token blacklist, etc.)
              Resources added here as they are implemented in later stories.

    Shutdown: gracefully close connections.
    """
    # ── Startup ────────────────────────────────────────────────────────────
    # Placeholder — Redis client and other shared state will be initialised
    # here in US-03 (token blacklist) and US-09 (session store).
    print(f"[startup] {settings.APP_NAME} v{settings.APP_VERSION} — env={settings.APP_ENV}")

    yield  # application runs here

    # ── Shutdown ───────────────────────────────────────────────────────────
    print(f"[shutdown] {settings.APP_NAME} shutting down gracefully.")


# ── Application instance ───────────────────────────────────────────────────────

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Content AI Service — generates summaries, MCQ quizzes, "
        "concept questions, and coding problems from a URL. "
        "Powered by Google Gemini via Pydantic-AI."
    ),
    docs_url="/docs",          # Swagger UI
    redoc_url="/redoc",        # ReDoc UI
    openapi_url="/openapi.json",
    lifespan=lifespan,
)


# ── Middleware ─────────────────────────────────────────────────────────────────

# CORS — restrict origins in production via environment config
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.APP_ENV == "development" else [],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Audit logging middleware will be added here in US-10 (T-053)
# app.add_middleware(AuditMiddleware)


# ── Global exception handlers ──────────────────────────────────────────────────

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """
    Return a consistent 400 JSON envelope for Pydantic validation errors.
    Converts FastAPI's default 422 Unprocessable Entity to 400 Bad Request
    to match the API specification.
    """
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "status": {
                "success": False,
                "error_message": (
                    f"Invalid request payload. "
                    f"{exc.errors()[0]['loc'][-1]}: {exc.errors()[0]['msg']}"
                    if exc.errors() else "Invalid request payload."
                ),
            }
        },
    )


@app.exception_handler(Exception)
async def generic_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """
    Catch-all for unhandled exceptions.
    Returns 500 without leaking internal details.
    """
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "status": {
                "success": False,
                "error_message": "An unexpected error occurred. Please retry.",
            }
        },
    )


# ── Register versioned API router ──────────────────────────────────────────────

app.include_router(api_v1_router, prefix="/api/v1")


# ── Root redirect (convenience) ────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
async def root() -> JSONResponse:
    """Redirect root to API docs."""
    return JSONResponse(
        content={
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/docs",
            "health": "/api/v1/health",
        }
    )
