"""Audit log, domain event, and webhook schemas."""

from typing import Any

from pydantic import BaseModel, Field

from backend.schemas.common import utc_now_iso


class AuditLogEntry(BaseModel):
    """Immutable security/compliance audit log entry stored in DynamoDB."""

    audit_id: str
    actor_user_id: str | None = None
    action: str
    resource_type: str
    resource_id: str
    outcome: str = "success"  # "success" | "denied" | "failure"
    request_id: str | None = None
    ip_address: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=utc_now_iso)
    ttl: int | None = None


class DomainEvent(BaseModel):
    """EventBridge / SNS event envelope emitted on state transitions."""

    event_id: str
    event_type: str
    source: str = "skillvault.backend"
    detail_type: str
    owner_user_id: str | None = None
    resource_id: str | None = None
    correlation_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    occurred_at: str = Field(default_factory=utc_now_iso)


class WebhookAckResponse(BaseModel):
    """Acknowledgement returned for verified inbound webhooks."""

    received: bool = True
    delivery_id: str | None = None
    event: str | None = None
    action: str | None = None
