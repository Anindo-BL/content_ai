
"""
app/api/v1/router.py
---------------------
Versioned API router for /api/v1

Registers all sub-routers for the v1 API surface.
New routers (auth, content, chat, metrics, audit) are added here
as they are implemented in subsequent user stories.

Import this router once in app/main.py — do not import individual
sub-routers anywhere else to keep the entry-point clean.
"""

from fastapi import APIRouter

from app.api.v1.routers.health import router as health_router

# ── Root v1 router ─────────────────────────────────────────────────────────────
# All routes registered here are automatically prefixed with /api/v1
# by the include_router call in app/main.py.

api_v1_router = APIRouter()

# ── Registered sub-routers ─────────────────────────────────────────────────────
# Health  (T-004)  — no auth required, no prefix beyond /api/v1
api_v1_router.include_router(health_router)

# Future routers — uncomment as each user story is implemented:
# US-02 / US-03  auth
# from app.api.v1.routers.auth import router as auth_router
# api_v1_router.include_router(auth_router, prefix="/auth", tags=["Auth"])

# US-06  content generation
# from app.api.v1.routers.content import router as content_router
# api_v1_router.include_router(content_router, prefix="/content", tags=["Content"])

# US-09  chat
# from app.api.v1.routers.chat import router as chat_router
# api_v1_router.include_router(chat_router, prefix="/content", tags=["Chat"])

# US-08  metrics
# from app.api.v1.routers.metrics import router as metrics_router
# api_v1_router.include_router(metrics_router, prefix="/metrics", tags=["Metrics"])

# US-10  audit logs
# from app.api.v1.routers.audit import router as audit_router
# api_v1_router.include_router(audit_router, prefix="/audit", tags=["Audit"])
