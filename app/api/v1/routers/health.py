"""
app/api/v1/routers/health.py
-----------------------------
GET /api/v1/health

Returns service liveness status with a UTC timestamp.
No authentication required — used by infrastructure / load balancer probes.

Note: This is the Phase 1 stub implementation.
      Phase 4 (US-11) will extend this to also probe
      Gemini API and Redis reachability with latency_ms per dependency.
"""

from datetime import datetime, timezone

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["Health"])


# ── Response model ─────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    """
    Phase 1 health response.

    status:    'healthy' | 'degraded' | 'unhealthy'
    version:   application version string
    timestamp: UTC ISO 8601 datetime of this check
    """
    status: str
    version: str
    timestamp: str


# ── Route ─────────────────────────────────────────────────────────────────────

@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health check",
    description=(
        "Liveness check. Returns **200** when the service is running. "
        "No authentication required. "
        "Phase 4 will extend this to include Gemini API and Redis dependency probes."
    ),
)
async def health_check() -> HealthResponse:
    """
    T-004 — Health stub.

    Always returns HTTP 200 with status='healthy' while the service
    is able to handle requests.  Infrastructure probes should treat
    any non-200 response as a service failure.
    """
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
