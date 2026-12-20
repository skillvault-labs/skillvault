"""Amazon S3 artifact storage with encryption, size limits, and presigned URLs."""

import json
from typing import Any

import boto3
from botocore.exceptions import ClientError

from backend.core.config import Settings
from backend.core.exceptions import ExternalServiceError, NotFoundError, ValidationError
from backend.security.validation import sanitize_filename, validate_identifier


class S3ArtifactStore:
    """Tenant-isolated S3 object store for evidence bundles and portfolio exports."""

    def __init__(self, settings: Settings, *, client: Any | None = None) -> None:
        self.settings = settings
        self.bucket = settings.s3_artifacts_bucket
        if client is not None:
            self._client = client
        elif self.bucket:
            endpoint_url = settings.s3_endpoint_url or settings.aws_endpoint_url
            kwargs: dict[str, Any] = {"region_name": settings.aws_region}
            if endpoint_url:
                kwargs["endpoint_url"] = endpoint_url
            self._client = boto3.client("s3", **kwargs)
        else:
            self._client = None

    def _ensure_configured(self) -> None:
        if not self.bucket or self._client is None:
            raise ExternalServiceError("S3 artifact storage is not configured")

    def build_object_key(self, owner_user_id: str, category: str, filename: str) -> str:
        """Build a tenant-isolated S3 object key preventing path traversal."""
        uid = validate_identifier(owner_user_id, field_name="owner_user_id")
        cat = sanitize_filename(category, fallback="general")
        safe_name = sanitize_filename(filename, fallback="artifact.json")
        return f"users/{uid}/{cat}/{safe_name}"

    def _sse_params(self) -> dict[str, str]:
        if self.settings.s3_kms_key_id:
            return {
                "ServerSideEncryption": "aws:kms",
                "SSEKMSKeyId": self.settings.s3_kms_key_id,
            }
        return {"ServerSideEncryption": "AES256"}

    def put_bytes(
        self,
        key: str,
        body: bytes,
        *,
        content_type: str = "application/octet-stream",
        metadata: dict[str, str] | None = None,
    ) -> str:
        self._ensure_configured()
        if len(body) > self.settings.s3_max_upload_bytes:
            raise ValidationError("Artifact exceeds maximum allowed upload size")
        params: dict[str, Any] = {
            "Bucket": self.bucket,
            "Key": key,
            "Body": body,
            "ContentType": content_type,
            **self._sse_params(),
        }
        if metadata:
            params["Metadata"] = metadata
        try:
            self._client.put_object(**params)
        except ClientError as exc:
            raise ExternalServiceError("Failed to upload artifact to S3") from exc
        return key

    def put_json(self, key: str, payload: dict[str, Any], *, metadata: dict[str, str] | None = None) -> str:
        body = json.dumps(payload, default=str, ensure_ascii=False).encode("utf-8")
        return self.put_bytes(key, body, content_type="application/json", metadata=metadata)

    def get_bytes(self, key: str) -> bytes:
        self._ensure_configured()
        try:
            resp = self._client.get_object(Bucket=self.bucket, Key=key)
            return resp["Body"].read()
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code")
            if code in ("NoSuchKey", "404"):
                raise NotFoundError("Artifact not found") from exc
            raise ExternalServiceError("Failed to download artifact from S3") from exc

    def get_json(self, key: str) -> dict[str, Any]:
        return json.loads(self.get_bytes(key).decode("utf-8"))

    def generate_presigned_download_url(self, key: str, *, expires_in: int | None = None) -> str:
        self._ensure_configured()
        ttl = min(expires_in or self.settings.s3_presigned_url_ttl_seconds, 3600)
        try:
            return self._client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": key},
                ExpiresIn=ttl,
            )
        except ClientError as exc:
            raise ExternalServiceError("Failed to generate presigned download URL") from exc

    def generate_presigned_upload_url(
        self,
        key: str,
        *,
        content_type: str = "application/json",
        expires_in: int | None = None,
    ) -> str:
        self._ensure_configured()
        ttl = min(expires_in or self.settings.s3_presigned_url_ttl_seconds, 3600)
        try:
            return self._client.generate_presigned_url(
                "put_object",
                Params={"Bucket": self.bucket, "Key": key, "ContentType": content_type},
                ExpiresIn=ttl,
            )
        except ClientError as exc:
            raise ExternalServiceError("Failed to generate presigned upload URL") from exc

    def delete_object(self, key: str) -> None:
        self._ensure_configured()
        try:
            self._client.delete_object(Bucket=self.bucket, Key=key)
        except ClientError as exc:
            raise ExternalServiceError("Failed to delete artifact from S3") from exc
