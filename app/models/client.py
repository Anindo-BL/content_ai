"""
app/models/client.py
---------------------
Pydantic models for Client Registration and Management 

"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ── Request models ─────────────────────────────────────────────────────────────

class ClientRegisterRequest(BaseModel):
    """
    Request body for POST /api/v1/auth/clients/register.

    Fields:
        app_name    : Unique human-readable name for the client application.
        description : Optional description of the application's purpose.
    """
    app_name: str = Field(
        ...,
        min_length=3,
        max_length=100,
        description="Unique human-readable name for the client application.",
        examples=["ReviewAI Backend"],
    )
    description: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Brief description of the application's purpose.",
        examples=["Main backend service calling Review AI APIs"],
    )


# ── Response models ────────────────────────────────────────────────────────────

class ClientRegisterResponse(BaseModel):
    """
    Response body for POST /api/v1/auth/clients/register.

    Note: client_secret is intentionally NOT returned.
          The environment is controlled — token-based auth is handled
          separately in US-03 without requiring a secret exchange here.
    """
    client_id: str = Field(
        description="System-generated unique identifier for this client.",
        examples=["client-reviewai-backend-a1b2"],
    )
    app_name: str = Field(
        description="Echoes the registered application name.",
    )
    description: Optional[str] = Field(
        default=None,
        description="Application description.",
    )
    active: bool = Field(
        default=True,
        description="Whether this client is currently active.",
    )
    created_at: datetime = Field(
        description="UTC timestamp of registration.",
    )


class ClientListItem(BaseModel):
    """
    A single item in the GET /api/v1/auth/clients response list.
    """
    client_id: str
    app_name: str
    description: Optional[str] = None
    active: bool
    created_at: datetime


class ClientListResponse(BaseModel):
    """
    Response body for GET /api/v1/auth/clients.
    """
    total: int = Field(description="Total number of client records returned.")
    clients: list[ClientListItem]


class ClientDeregisterResponse(BaseModel):
    """
    Response body for DELETE /api/v1/auth/clients/{client_id}.
    """
    client_id: str
    deregistered: bool
    deregistered_at: datetime


# ── Internal store model ───────────────────────────────────────────────────────

class ClientRecord(BaseModel):
    """
    Internal model representing a stored client record.
    This is what gets written to the JSON store — never exposed via API.
    """
    client_id: str
    app_name: str
    description: Optional[str] = None
    active: bool = True
    created_at: datetime

    def to_list_item(self) -> ClientListItem:
        """Convert internal record to API-safe list item."""
        return ClientListItem(
            client_id=self.client_id,
            app_name=self.app_name,
            description=self.description,
            active=self.active,
            created_at=self.created_at,
        )

    def to_register_response(self) -> ClientRegisterResponse:
        """Convert internal record to registration response."""
        return ClientRegisterResponse(
            client_id=self.client_id,
            app_name=self.app_name,
            description=self.description,
            active=self.active,
            created_at=self.created_at,
        )
