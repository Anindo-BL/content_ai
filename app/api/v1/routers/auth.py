"""
app/api/v1/routers/auth.py
---------------------------

This module implements the client registration endpoints for the authentication system.
Client Registration API
— POST /api/v1/auth/clients/register
— GET  /api/v1/auth/clients
— DELETE /api/v1/auth/clients/{client_id}


Design decisions:
  - No client_secret in request or response (controlled environment)
  - Dual persistence: in-memory + JSON file (via ClientStore)
  - Soft delete on deregister (record kept, active=False)
  - Bearer token auth is NOT yet enforced here , to be added
    when verify_token dependency is implemented.
    Placeholder comments show exactly where it plugs in.
"""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.models.client import (
    ClientDeregisterResponse,
    ClientListResponse,
    ClientRegisterRequest,
    ClientRegisterResponse,
)
from app.services.client_store import ClientStore
from app.services.dependencies import get_client_store

router = APIRouter(tags=["Auth — Client Registration"])


# Register client ─────────────────────────────────────────────────────

@router.post(
    "/clients/register",
    response_model=ClientRegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new client application",
    description=(
        "Registers a new backend client application. "
        "Returns a system-generated **client_id** that the client uses "
        "when requesting a bearer token (US-03). "
        "No client_secret is issued — the environment is controlled."
    ),
)
async def register_client(
    request: ClientRegisterRequest,
    store: ClientStore = Depends(get_client_store),
    # US-03: admin token check will be added here as:
    # _: str = Depends(verify_token),
) -> ClientRegisterResponse:
    """
    Register a new client.

    - Generates a unique client_id (prefixed UUID)
    - Persists to in-memory store AND data/clients.json
    - Returns 409 if app_name is already registered
    - Returns 201 with ClientRegisterResponse on success
    """
    try:
        record = store.register(
            app_name=request.app_name,
            description=request.description,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "status": {
                    "success": False,
                    "error_message": str(exc),
                }
            },
        )

    return record.to_register_response()


# ── List clients ────────────────────────────────────────────────────────

@router.get(
    "/clients",
    response_model=ClientListResponse,
    status_code=status.HTTP_200_OK,
    summary="List all registered client applications",
    description=(
        "Returns all registered client applications. "
        "Use the **active** query parameter to filter by status. "
        "client_secret is never returned in any listing response."
    ),
)
async def list_clients(
    active: Optional[bool] = Query(
        default=None,
        description="Filter by active status. Omit to return all clients.",
    ),
    store: ClientStore = Depends(get_client_store),
    # US-03: admin token check will be added here as:
    # _: str = Depends(verify_token),
) -> ClientListResponse:
    """
    List registered clients.

    - active=true  → only active clients
    - active=false → only inactive (deregistered) clients
    - omit active  → all clients
    """
    records = store.list_all(active_only=active)
    return ClientListResponse(
        total=len(records),
        clients=[r.to_list_item() for r in records],
    )


# ── T-011: Deregister client ───────────────────────────────────────────────────

@router.delete(
    "/clients/{client_id}",
    response_model=ClientDeregisterResponse,
    status_code=status.HTTP_200_OK,
    summary="Deregister a client application",
    description=(
        "Marks a client application as inactive (soft delete). "
        "The record is retained for audit purposes. "
        "All active tokens issued to this client should be treated as "
        "invalid — token blacklisting is enforced in US-03."
    ),
)
async def deregister_client(
    client_id: str,
    store: ClientStore = Depends(get_client_store),
    # US-03: admin token check will be added here as:
    # _: str = Depends(verify_token),
) -> ClientDeregisterResponse:
    """
    Deregister (soft-delete) a client.

    - Returns 404 if client_id does not exist
    - Returns 200 with deregistered:true on success
    - Persists the inactive state to data/clients.json
    """
    try:
        store.deregister(client_id)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "status": {
                    "success": False,
                    "error_message": f"Client '{client_id}' not found.",
                }
            },
        )

    return ClientDeregisterResponse(
        client_id=client_id,
        deregistered=True,
        deregistered_at=datetime.now(timezone.utc),
    )
