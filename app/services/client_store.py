"""
app/services/client_store.py
-----------------------------
Client store with dual persistence: in-memory + JSON file.

Design:
  - In-memory dict is the primary read/write layer (fast, no I/O on every call)
  - JSON file is kept in sync on every write (register / deregister)
  - On startup the service loads the JSON file into memory so registered
    clients survive a service restart
  - JSON file location is configurable via DATA_DIR setting (default: ./data/)

Thread safety:
  - FastAPI runs in a single asyncio event loop; no threading issues for
    the in-memory dict or file writes in this implementation.
  - For multi-worker deployments (uvicorn --workers N) switch the store
    to Redis or a proper database — the interface stays the same.
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.models.client import ClientRecord


# ── Default data directory ─────────────────────────────────────────────────────
DATA_DIR = Path("data")
CLIENTS_FILE = DATA_DIR / "clients.json"


class ClientStore:
    """
    T-008 — Manages registered API clients.

    Stores client records in memory (dict keyed by client_id) and
    persists the full list to a JSON file on every mutation.

    Usage (via FastAPI dependency injection):
        store = ClientStore()          # one instance at app startup
        store.load()                   # load from JSON file if it exists
        Depends(get_client_store)      # inject into route handlers
    """

    def __init__(self, data_file: Path = CLIENTS_FILE) -> None:
        self._store: dict[str, ClientRecord] = {}
        self._data_file = data_file

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def load(self) -> None:
        """
        Load clients from JSON file into memory.
        Called once at application startup (lifespan).
        Safe to call even if the file does not exist yet.
        """
        self._data_file.parent.mkdir(parents=True, exist_ok=True)

        if not self._data_file.exists():
            return

        try:
            raw = json.loads(self._data_file.read_text(encoding="utf-8"))
            for item in raw:
                record = ClientRecord.model_validate(item)
                self._store[record.client_id] = record
        except (json.JSONDecodeError, ValueError):
            # Corrupt file — start with empty store, do not crash
            self._store = {}

    def _persist(self) -> None:
        """
        Write the current in-memory store to the JSON file.
        Called after every mutation (register / deregister).
        """
        self._data_file.parent.mkdir(parents=True, exist_ok=True)
        records = [r.model_dump(mode="json") for r in self._store.values()]
        self._data_file.write_text(
            json.dumps(records, indent=2, default=str),
            encoding="utf-8",
        )

    # ── Read operations ───────────────────────────────────────────────────────

    def get_by_id(self, client_id: str) -> Optional[ClientRecord]:
        """Return client record by client_id, or None if not found."""
        return self._store.get(client_id)

    def get_by_name(self, app_name: str) -> Optional[ClientRecord]:
        """Return client record by app_name, or None if not found."""
        for record in self._store.values():
            if record.app_name == app_name:
                return record
        return None

    def list_all(self, active_only: Optional[bool] = None) -> list[ClientRecord]:
        """
        Return all client records.

        Args:
            active_only: If True  → return only active clients.
                         If False → return only inactive clients.
                         If None  → return all clients.
        """
        records = list(self._store.values())
        if active_only is True:
            records = [r for r in records if r.active]
        elif active_only is False:
            records = [r for r in records if not r.active]
        return sorted(records, key=lambda r: r.created_at)

    def count(self) -> int:
        """Return total number of registered clients."""
        return len(self._store)

    # ── Write operations ──────────────────────────────────────────────────────

    def register(
        self,
        app_name: str,
        description: Optional[str] = None,
    ) -> ClientRecord:
        """
        Register a new client.

        Generates a prefixed UUID client_id.
        Persists to JSON file immediately.

        Args:
            app_name:    Unique application name.
            description: Optional application description.

        Returns:
            The newly created ClientRecord.

        Raises:
            ValueError: If a client with the same app_name already exists.
        """
        if self.get_by_name(app_name) is not None:
            raise ValueError(
                f"A client with app_name '{app_name}' is already registered."
            )

        # Generate a short, readable client_id
        short_id = str(uuid.uuid4()).replace("-", "")[:8]
        safe_name = app_name.lower().replace(" ", "-")[:20]
        client_id = f"client-{safe_name}-{short_id}"

        record = ClientRecord(
            client_id=client_id,
            app_name=app_name,
            description=description,
            active=True,
            created_at=datetime.now(timezone.utc),
        )

        self._store[client_id] = record
        self._persist()
        return record

    def deregister(self, client_id: str) -> ClientRecord:
        """
        Mark a client as inactive (soft delete).

        Persists to JSON file immediately.

        Args:
            client_id: The client to deregister.

        Returns:
            The updated ClientRecord.

        Raises:
            KeyError: If client_id does not exist.
        """
        record = self._store.get(client_id)
        if record is None:
            raise KeyError(f"Client '{client_id}' not found.")

        # Soft delete — mark inactive, keep the record
        updated = record.model_copy(update={"active": False})
        self._store[client_id] = updated
        self._persist()
        return updated
