"""Amazon EventBridge and SNS domain event publisher."""

import json
import logging
import uuid
from typing import Any

import boto3
from botocore.exceptions import ClientError

from backend.core.config import Settings
from backend.core.logging import get_request_id
from backend.schemas.audit import DomainEvent

logger = logging.getLogger(__name__)


class EventPublisher:
    """Publishes structured SkillVault domain events to EventBridge and optional SNS."""

    def __init__(
        self,
        settings: Settings,
        *,
        events_client: Any | None = None,
        sns_client: Any | None = None,
    ) -> None:
        self.settings = settings
        self.bus_name = settings.event_bus_name
        self.topic_arn = settings.sns_notifications_topic_arn
        self.enabled = settings.events_enabled

        if events_client is not None:
            self._events = events_client
        elif self.enabled and self.bus_name:
            kwargs: dict[str, Any] = {"region_name": settings.aws_region}
            if settings.aws_endpoint_url:
                kwargs["endpoint_url"] = settings.aws_endpoint_url
            self._events = boto3.client("events", **kwargs)
        else:
            self._events = None

        if sns_client is not None:
            self._sns = sns_client
        elif self.enabled and self.topic_arn:
            kwargs = {"region_name": settings.aws_region}
            if settings.aws_endpoint_url:
                kwargs["endpoint_url"] = settings.aws_endpoint_url
            self._sns = boto3.client("sns", **kwargs)
        else:
            self._sns = None

    def publish(
        self,
        event_type: str,
        *,
        owner_user_id: str | None = None,
        resource_id: str | None = None,
        payload: dict[str, Any] | None = None,
        correlation_id: str | None = None,
    ) -> DomainEvent:
        """Build and publish a domain event (best-effort, never crashes core writes)."""
        event = DomainEvent(
            event_id=str(uuid.uuid4()),
            event_type=event_type,
            detail_type=event_type,
            owner_user_id=owner_user_id,
            resource_id=resource_id,
            correlation_id=correlation_id or get_request_id(),
            payload=payload or {},
        )

        if not self.enabled:
            return event

        detail_json = event.model_dump_json()

        if self._events is not None and self.bus_name:
            try:
                self._events.put_events(
                    Entries=[
                        {
                            "Source": event.source,
                            "DetailType": event.detail_type,
                            "Detail": detail_json,
                            "EventBusName": self.bus_name,
                        }
                    ]
                )
            except ClientError as exc:
                logger.warning("Failed to publish EventBridge event %s: %s", event_type, exc)

        if self._sns is not None and self.topic_arn:
            try:
                self._sns.publish(
                    TopicArn=self.topic_arn,
                    Subject=event_type[:100],
                    Message=json.dumps(event.model_dump(), default=str),
                )
            except ClientError as exc:
                logger.warning("Failed to publish SNS notification %s: %s", event_type, exc)

        return event
