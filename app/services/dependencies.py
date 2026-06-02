"""
app/services/dependencies.py
-----------------------------
FastAPI dependency providers for shared services.

All route handlers use Depends() to access services — never instantiate
services directly inside route functions. This keeps tests clean because
tests can override dependencies with fakes/mocks.
"""

from functools import lru_cache

from app.services.client_store import ClientStore


# ── Client store singleton ─────────────────────────────────────────────────────

@lru_cache
def get_client_store() -> ClientStore:
    """
    Return the application-wide ClientStore singleton.

    lru_cache ensures only one instance is ever created.
    The store loads its JSON file on first call.

    Usage in route handlers:
        from fastapi import Depends
        from app.services.dependencies import get_client_store

        @router.post("/register")
        async def register(store: ClientStore = Depends(get_client_store)):
            ...
    """
    store = ClientStore()
    store.load()
    return store
