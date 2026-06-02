"""
tests/test_client_registration.py
-----------------------------------
Tests for Client Registration API
         Covers register, list, deregister

All tests use:
  - httpx.AsyncClient via ASGITransport (no real HTTP)
  - A fresh in-memory ClientStore per test (tmp_path fixture)
  - No external services called
"""

import json
import pytest
from httpx import AsyncClient
from app.main import app
from app.services.client_store import ClientStore
from app.services.dependencies import get_client_store


# ── Fixtures ───────────────────────────────────────────────────────────────────

@pytest.fixture
def fresh_store(tmp_path):
    """
    Return a clean ClientStore backed by a temp JSON file.
    Overrides the app-level singleton for the duration of each test.
    """
    store = ClientStore(data_file=tmp_path / "clients.json")
    store.load()
    return store


@pytest.fixture
async def client(fresh_store):
    """
    Async HTTP client with the app's client store overridden
    to use a fresh empty store for every test.
    """
    app.dependency_overrides[get_client_store] = lambda: fresh_store
    async with AsyncClient(
        transport=__import__("httpx").ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
    app.dependency_overrides.clear()


# ── Helper ─────────────────────────────────────────────────────────────────────

async def register(client, app_name="TestApp", description="A test app"):
    """Convenience wrapper for the register endpoint."""
    return await client.post(
        "/api/v1/auth/clients/register",
        json={"app_name": app_name, "description": description},
    )


# ══════════════════════════════════════════════════════════════════════════════
# T-009 — POST /api/v1/auth/clients/register
# ══════════════════════════════════════════════════════════════════════════════

class TestRegisterClient:

    async def test_register_returns_201(self, client):
        """Successful registration returns HTTP 201."""
        response = await register(client)
        assert response.status_code == 201

    async def test_register_response_has_client_id(self, client):
        """Response must include a generated client_id."""
        response = await register(client)
        data = response.json()
        assert "client_id" in data
        assert data["client_id"].startswith("client-")

    async def test_register_response_has_no_client_secret(self, client):
        """client_secret must NEVER appear in the response."""
        response = await register(client)
        data = response.json()
        assert "client_secret" not in data

    async def test_register_echoes_app_name(self, client):
        """Response must echo back the submitted app_name."""
        response = await register(client, app_name="MyService")
        assert response.json()["app_name"] == "MyService"

    async def test_register_echoes_description(self, client):
        """Response must echo back the submitted description."""
        response = await register(client, description="My description")
        assert response.json()["description"] == "My description"

    async def test_register_active_is_true(self, client):
        """Newly registered client must have active=True."""
        response = await register(client)
        assert response.json()["active"] is True

    async def test_register_created_at_present(self, client):
        """Response must include a valid ISO 8601 created_at timestamp."""
        from datetime import datetime
        response = await register(client)
        created_at = response.json()["created_at"]
        assert datetime.fromisoformat(created_at) is not None

    async def test_register_duplicate_name_returns_409(self, client):
        """Registering the same app_name twice must return 409 Conflict."""
        await register(client, app_name="DuplicateApp")
        response = await register(client, app_name="DuplicateApp")
        assert response.status_code == 409

    async def test_register_duplicate_error_message(self, client):
        """409 response must include a meaningful error_message."""
        await register(client, app_name="DuplicateApp")
        response = await register(client, app_name="DuplicateApp")
        detail = response.json()["detail"]
        assert detail["status"]["success"] is False
        assert "DuplicateApp" in detail["status"]["error_message"]

    async def test_register_missing_app_name_returns_400(self, client):
        """Request without app_name must return 400 Bad Request."""
        response = await client.post(
            "/api/v1/auth/clients/register",
            json={"description": "No name given"},
        )
        assert response.status_code == 400

    async def test_register_app_name_too_short_returns_400(self, client):
        """app_name shorter than 3 chars must return 400."""
        response = await client.post(
            "/api/v1/auth/clients/register",
            json={"app_name": "AB"},
        )
        assert response.status_code == 400

    async def test_register_without_description_succeeds(self, client):
        """description is optional — omitting it must still return 201."""
        response = await client.post(
            "/api/v1/auth/clients/register",
            json={"app_name": "NoDescApp"},
        )
        assert response.status_code == 201
        assert response.json()["description"] is None

    async def test_register_persists_to_json_file(self, client, fresh_store, tmp_path):
        """Client must be written to the JSON file after registration."""
        await register(client, app_name="PersistApp")
        json_file = tmp_path / "clients.json"
        assert json_file.exists()
        records = json.loads(json_file.read_text())
        assert any(r["app_name"] == "PersistApp" for r in records)


# ══════════════════════════════════════════════════════════════════════════════
# T-010 — GET /api/v1/auth/clients
# ══════════════════════════════════════════════════════════════════════════════

class TestListClients:

    async def test_list_empty_store_returns_200(self, client):
        """Empty store must still return 200 with empty list."""
        response = await client.get("/api/v1/auth/clients")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["clients"] == []

    async def test_list_returns_registered_clients(self, client):
        """Registered clients must appear in the list."""
        await register(client, app_name="App1")
        await register(client, app_name="App2")
        response = await client.get("/api/v1/auth/clients")
        data = response.json()
        assert data["total"] == 2
        names = [c["app_name"] for c in data["clients"]]
        assert "App1" in names
        assert "App2" in names

    async def test_list_never_returns_client_secret(self, client):
        """client_secret must never appear in any list item."""
        await register(client, app_name="SecretTest")
        response = await client.get("/api/v1/auth/clients")
        for item in response.json()["clients"]:
            assert "client_secret" not in item

    async def test_list_filter_active_true(self, client):
        """active=true must return only active clients."""
        await register(client, app_name="ActiveApp")
        # Register and deregister a second client
        r2 = await register(client, app_name="InactiveApp")
        client_id = r2.json()["client_id"]
        await client.delete(f"/api/v1/auth/clients/{client_id}")

        response = await client.get("/api/v1/auth/clients?active=true")
        data = response.json()
        assert all(c["active"] is True for c in data["clients"])
        names = [c["app_name"] for c in data["clients"]]
        assert "ActiveApp" in names
        assert "InactiveApp" not in names

    async def test_list_filter_active_false(self, client):
        """active=false must return only inactive (deregistered) clients."""
        r = await register(client, app_name="ToDeregister")
        client_id = r.json()["client_id"]
        await client.delete(f"/api/v1/auth/clients/{client_id}")

        response = await client.get("/api/v1/auth/clients?active=false")
        data = response.json()
        assert all(c["active"] is False for c in data["clients"])

    async def test_list_total_matches_clients_length(self, client):
        """total field must always equal len(clients)."""
        await register(client, app_name="CountApp1")
        await register(client, app_name="CountApp2")
        response = await client.get("/api/v1/auth/clients")
        data = response.json()
        assert data["total"] == len(data["clients"])

    async def test_list_item_has_required_fields(self, client):
        """Each list item must have client_id, app_name, active, created_at."""
        await register(client, app_name="FieldCheckApp")
        response = await client.get("/api/v1/auth/clients")
        item = response.json()["clients"][0]
        for field in ("client_id", "app_name", "active", "created_at"):
            assert field in item, f"Missing field: {field}"


# ══════════════════════════════════════════════════════════════════════════════
# T-011 — DELETE /api/v1/auth/clients/{client_id}
# ══════════════════════════════════════════════════════════════════════════════

class TestDeregisterClient:

    async def test_deregister_returns_200(self, client):
        """Successful deregister returns HTTP 200."""
        r = await register(client, app_name="ToDelete")
        client_id = r.json()["client_id"]
        response = await client.delete(f"/api/v1/auth/clients/{client_id}")
        assert response.status_code == 200

    async def test_deregister_response_shape(self, client):
        """Response must have client_id, deregistered=True, deregistered_at."""
        r = await register(client, app_name="ShapeTest")
        client_id = r.json()["client_id"]
        response = await client.delete(f"/api/v1/auth/clients/{client_id}")
        data = response.json()
        assert data["client_id"] == client_id
        assert data["deregistered"] is True
        assert "deregistered_at" in data

    async def test_deregister_marks_client_inactive(self, client):
        """Deregistered client must appear as active=False in list."""
        r = await register(client, app_name="InactiveCheck")
        client_id = r.json()["client_id"]
        await client.delete(f"/api/v1/auth/clients/{client_id}")

        response = await client.get("/api/v1/auth/clients")
        clients = response.json()["clients"]
        match = next((c for c in clients if c["client_id"] == client_id), None)
        assert match is not None
        assert match["active"] is False

    async def test_deregister_unknown_id_returns_404(self, client):
        """DELETE with an unknown client_id must return 404."""
        response = await client.delete("/api/v1/auth/clients/unknown-id-xyz")
        assert response.status_code == 404

    async def test_deregister_404_error_message(self, client):
        """404 must include a meaningful error message."""
        response = await client.delete("/api/v1/auth/clients/no-such-client")
        detail = response.json()["detail"]
        assert detail["status"]["success"] is False
        assert "not found" in detail["status"]["error_message"].lower()

    async def test_deregister_persists_to_json_file(self, client, tmp_path):
        """Deregistered state must be persisted to the JSON file."""
        r = await register(client, app_name="PersistDeregApp")
        client_id = r.json()["client_id"]
        await client.delete(f"/api/v1/auth/clients/{client_id}")

        json_file = tmp_path / "clients.json"
        records = json.loads(json_file.read_text())
        match = next((rec for rec in records if rec["client_id"] == client_id), None)
        assert match is not None
        assert match["active"] is False

    async def test_deregister_soft_delete_record_retained(self, client):
        """Record must still exist after deregister (soft delete not hard delete)."""
        r = await register(client, app_name="SoftDeleteApp")
        client_id = r.json()["client_id"]
        await client.delete(f"/api/v1/auth/clients/{client_id}")

        # Record should still appear when listing all (no active filter)
        response = await client.get("/api/v1/auth/clients")
        client_ids = [c["client_id"] for c in response.json()["clients"]]
        assert client_id in client_ids


# ══════════════════════════════════════════════════════════════════════════════
# Store persistence — survive restart
# ══════════════════════════════════════════════════════════════════════════════

class TestStorePersistence:

    async def test_store_loads_from_json_on_startup(self, tmp_path):
        """
        Clients registered in one store instance must be visible
        in a new store instance pointed at the same JSON file.
        Simulates a service restart.
        """
        # First instance — register a client
        store1 = ClientStore(data_file=tmp_path / "clients.json")
        store1.load()
        store1.register(app_name="RestartApp", description="Survives restart")

        # Second instance — load the same file
        store2 = ClientStore(data_file=tmp_path / "clients.json")
        store2.load()

        record = store2.get_by_name("RestartApp")
        assert record is not None
        assert record.app_name == "RestartApp"
        assert record.active is True

    async def test_store_handles_missing_file_gracefully(self, tmp_path):
        """Store must start empty if JSON file does not exist yet."""
        store = ClientStore(data_file=tmp_path / "nonexistent.json")
        store.load()
        assert store.count() == 0

    async def test_store_handles_corrupt_file_gracefully(self, tmp_path):
        """Store must start empty if JSON file is corrupt."""
        bad_file = tmp_path / "clients.json"
        bad_file.write_text("{ this is not valid json %%%", encoding="utf-8")
        store = ClientStore(data_file=bad_file)
        store.load()
        assert store.count() == 0
