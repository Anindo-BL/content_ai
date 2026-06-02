"""
tests/test_health.py
---------------------
Verification tests for  (FastAPI wiring) and (health endpoint).

Tests run against the real app using httpx.AsyncClient + ASGITransport.
No external services are called.

Run:
    pytest tests/test_health.py -v
"""

import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app

# ── Health endpoint ────────────────────────────────────────────────────

class TestHealthEndpoint:
    """Tests for GET /api/v1/health (T-004)."""

    @pytest.mark.asyncio
    async def test_health_returns_200(self, client: AsyncClient):
        """Health endpoint must return HTTP 200."""
        response = await client.get("/api/v1/health")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_health_status_is_healthy(self, client: AsyncClient):
        """status field must be 'healthy'."""
        response = await client.get("/api/v1/health")
        data = response.json()
        assert data["status"] == "healthy"

    @pytest.mark.asyncio
    async def test_health_version_present(self, client: AsyncClient):
        """version field must be present and non-empty."""
        response = await client.get("/api/v1/health")
        data = response.json()
        assert "version" in data
        assert isinstance(data["version"], str)
        assert len(data["version"]) > 0

    @pytest.mark.asyncio
    async def test_health_timestamp_present(self, client: AsyncClient):
        """timestamp field must be present and ISO 8601 formatted."""
        from datetime import datetime
        response = await client.get("/api/v1/health")
        data = response.json()
        assert "timestamp" in data
        # Must parse as a valid ISO datetime
        parsed = datetime.fromisoformat(data["timestamp"])
        assert parsed is not None

    @pytest.mark.asyncio
    async def test_health_response_schema(self, client: AsyncClient):
        """Response must contain exactly the expected keys."""
        response = await client.get("/api/v1/health")
        data = response.json()
        assert set(data.keys()) == {"status", "version", "timestamp"}

    @pytest.mark.asyncio
    async def test_health_content_type_json(self, client: AsyncClient):
        """Response Content-Type must be application/json."""
        response = await client.get("/api/v1/health")
        assert "application/json" in response.headers["content-type"]

    @pytest.mark.asyncio
    async def test_health_no_auth_required(self, client: AsyncClient):
        """Health must return 200 without any Authorization header."""
        response = await client.get(
            "/api/v1/health",
            headers={}   # no Authorization header
        )
        assert response.status_code == 200


# ── T-003: Router wiring ──────────────────────────────────────────────────────

class TestRouterWiring:
    """Tests confirming the /api/v1 prefix is correctly wired (T-003)."""

    @pytest.mark.asyncio
    async def test_api_v1_prefix_responds(self, client: AsyncClient):
        """/api/v1/health must respond — confirms /api/v1 prefix is wired."""
        response = await client.get("/api/v1/health")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_unprefixed_health_not_found(self, client: AsyncClient):
        """/health without prefix must return 404."""
        response = await client.get("/health")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_root_endpoint_returns_service_info(self, client: AsyncClient):
        """Root / must return service name and docs link."""
        response = await client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "service" in data
        assert "docs" in data
        assert data["health"] == "/api/v1/health"

    @pytest.mark.asyncio
    async def test_openapi_schema_accessible(self, client: AsyncClient):
        """OpenAPI schema must be accessible at /openapi.json."""
        response = await client.get("/openapi.json")
        assert response.status_code == 200
        schema = response.json()
        assert schema["info"]["title"] == "Content AI Service"

    @pytest.mark.asyncio
    async def test_docs_accessible(self, client: AsyncClient):
        """Swagger UI must be accessible at /docs."""
        response = await client.get("/docs")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_unknown_route_returns_404(self, client: AsyncClient):
        """Unknown routes must return 404 not 500."""
        response = await client.get("/api/v1/unknown-route")
        assert response.status_code == 404


# ── Global exception handler ──────────────────────────────────────────────────

class TestExceptionHandlers:
    """Confirm global exception handlers return correct envelopes."""

    @pytest.mark.asyncio
    async def test_404_not_found_shape(self, client: AsyncClient):
        """404 responses must still be valid JSON."""
        response = await client.get("/api/v1/does-not-exist")
        assert response.status_code == 404
        assert response.headers["content-type"].startswith("application/json")
