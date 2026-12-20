"""Inbound GitHub webhook endpoint with HMAC-SHA256 verification."""

import json

from fastapi import APIRouter, Depends, Request

from backend.api.deps import ServiceContainer, get_container
from backend.core.exceptions import AuthenticationError, ExternalServiceError, ValidationError
from backend.schemas.audit import WebhookAckResponse
from backend.security.webhooks import verify_github_signature

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])


@router.post("/github", response_model=WebhookAckResponse)
async def github_webhook(
    request: Request,
    container: ServiceContainer = Depends(get_container),
) -> WebhookAckResponse:
    """Verify and acknowledge signed GitHub webhook deliveries."""
    secret = container.settings.github_webhook_secret
    if not secret:
        raise ExternalServiceError("GitHub webhook secret is not configured")

    raw_body = await request.body()
    signature = request.headers.get("X-Hub-Signature-256")
    if not verify_github_signature(raw_body, signature, secret):
        container.record_audit(
            actor_user_id=None,
            action="webhook.github.rejected",
            resource_type="webhook",
            resource_id=request.headers.get("X-GitHub-Delivery", "unknown"),
            outcome="denied",
            ip_address=request.client.host if request.client else None,
        )
        raise AuthenticationError("Invalid webhook signature", error_code="INVALID_WEBHOOK_SIGNATURE")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception as exc:
        raise ValidationError("Invalid JSON webhook payload") from exc

    event_name = request.headers.get("X-GitHub-Event")
    delivery_id = request.headers.get("X-GitHub-Delivery")
    action = payload.get("action") if isinstance(payload, dict) else None

    container.events.publish(
        f"github.webhook.{event_name or 'unknown'}",
        resource_id=delivery_id,
        payload={"event": event_name, "action": action},
    )

    return WebhookAckResponse(
        received=True,
        delivery_id=delivery_id,
        event=event_name,
        action=action,
    )
