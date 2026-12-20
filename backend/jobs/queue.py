"""Amazon SQS asynchronous job queue with DLQ inspection support."""

import json
from dataclasses import dataclass
from typing import Any

import boto3
from botocore.exceptions import ClientError

from backend.core.config import Settings
from backend.core.exceptions import ExternalServiceError


@dataclass
class QueueMessage:
    """Normalized SQS message received by a worker."""

    message_id: str
    receipt_handle: str
    body: dict[str, Any]
    attributes: dict[str, str]
    receive_count: int = 1


class JobQueue:
    """SQS producer/consumer wrapper supporting delay, visibility timeout, and DLQ."""

    def __init__(self, settings: Settings, *, client: Any | None = None) -> None:
        self.settings = settings
        self.queue_url = settings.sqs_job_queue_url
        self.dlq_url = settings.sqs_dlq_url
        if client is not None:
            self._client = client
        elif self.queue_url or self.dlq_url:
            endpoint_url = settings.sqs_endpoint_url or settings.aws_endpoint_url
            kwargs: dict[str, Any] = {"region_name": settings.aws_region}
            if endpoint_url:
                kwargs["endpoint_url"] = endpoint_url
            self._client = boto3.client("sqs", **kwargs)
        else:
            self._client = None

    @property
    def is_configured(self) -> bool:
        return bool(self.queue_url and self._client is not None)

    def health_check(self) -> bool:
        if not self.is_configured:
            return False
        try:
            self._client.get_queue_attributes(
                QueueUrl=self.queue_url,
                AttributeNames=["ApproximateNumberOfMessages"],
            )
            return True
        except Exception:
            return False

    def enqueue(
        self,
        body: dict[str, Any],
        *,
        delay_seconds: int = 0,
        correlation_id: str | None = None,
        job_type: str | None = None,
    ) -> str:
        """Send a JSON job message to SQS and return its MessageId."""
        if not self.is_configured:
            raise ExternalServiceError("SQS job queue is not configured")
        attrs: dict[str, dict[str, str]] = {}
        if correlation_id:
            attrs["correlation_id"] = {"DataType": "String", "StringValue": correlation_id}
        if job_type:
            attrs["job_type"] = {"DataType": "String", "StringValue": job_type}
        try:
            resp = self._client.send_message(
                QueueUrl=self.queue_url,
                MessageBody=json.dumps(body, default=str),
                DelaySeconds=max(0, min(900, int(delay_seconds))),
                MessageAttributes=attrs,
            )
            return str(resp["MessageId"])
        except ClientError as exc:
            raise ExternalServiceError("Failed to enqueue job to SQS") from exc

    def receive(
        self,
        *,
        max_messages: int = 5,
        wait_time_seconds: int = 0,
        visibility_timeout: int | None = None,
    ) -> list[QueueMessage]:
        """Receive up to ``max_messages`` (1-10) messages from the job queue."""
        if not self.is_configured:
            return []
        params: dict[str, Any] = {
            "QueueUrl": self.queue_url,
            "MaxNumberOfMessages": max(1, min(10, max_messages)),
            "WaitTimeSeconds": max(0, min(20, wait_time_seconds)),
            "MessageAttributeNames": ["All"],
            "AttributeNames": ["ApproximateReceiveCount"],
        }
        if visibility_timeout is not None:
            params["VisibilityTimeout"] = visibility_timeout
        try:
            resp = self._client.receive_message(**params)
        except ClientError as exc:
            raise ExternalServiceError("Failed to receive jobs from SQS") from exc

        messages: list[QueueMessage] = []
        for msg in resp.get("Messages", []):
            attrs = {
                k: v.get("StringValue", "")
                for k, v in msg.get("MessageAttributes", {}).items()
            }
            receive_count = int(msg.get("Attributes", {}).get("ApproximateReceiveCount", 1))
            messages.append(
                QueueMessage(
                    message_id=str(msg["MessageId"]),
                    receipt_handle=str(msg["ReceiptHandle"]),
                    body=json.loads(msg["Body"]),
                    attributes=attrs,
                    receive_count=receive_count,
                )
            )
        return messages

    def ack(self, receipt_handle: str) -> None:
        """Delete a successfully processed (or dead-lettered) message."""
        if not self.is_configured:
            return
        try:
            self._client.delete_message(QueueUrl=self.queue_url, ReceiptHandle=receipt_handle)
        except ClientError as exc:
            raise ExternalServiceError("Failed to delete message from SQS") from exc

    def send_to_dlq(self, body: dict[str, Any], *, reason: str) -> str | None:
        """Explicitly route an unrecoverable job payload to the configured DLQ."""
        if not self.dlq_url or self._client is None:
            return None
        try:
            resp = self._client.send_message(
                QueueUrl=self.dlq_url,
                MessageBody=json.dumps({**body, "dlq_reason": reason[:500]}, default=str),
            )
            return str(resp["MessageId"])
        except ClientError as exc:
            raise ExternalServiceError("Failed to send message to DLQ") from exc

    def peek_dlq(self, *, max_messages: int = 10) -> list[dict[str, Any]]:
        """Non-destructively inspect dead-letter queue messages for admin diagnostics."""
        if not self.dlq_url or self._client is None:
            return []
        try:
            resp = self._client.receive_message(
                QueueUrl=self.dlq_url,
                MaxNumberOfMessages=max(1, min(10, max_messages)),
                VisibilityTimeout=0,
                WaitTimeSeconds=0,
            )
        except ClientError as exc:
            raise ExternalServiceError("Failed to inspect DLQ") from exc
        results = []
        for msg in resp.get("Messages", []):
            try:
                body = json.loads(msg.get("Body", "{}"))
            except json.JSONDecodeError:
                body = {"raw": msg.get("Body", "")}
            results.append({"message_id": msg.get("MessageId"), "body": body})
        return results
