"""AWS Secrets Manager and SSM Parameter Store loader with TTL caching."""

import json
import os
import threading
import time
from typing import Any

import boto3
from botocore.exceptions import ClientError

from backend.core.config import Settings
from backend.core.exceptions import ExternalServiceError


class SecretsProvider:
    """Cached secret/parameter reader with optional environment variable fallback."""

    def __init__(
        self,
        settings: Settings,
        *,
        secrets_client: Any | None = None,
        ssm_client: Any | None = None,
    ) -> None:
        self.settings = settings
        self.ttl_seconds = settings.secrets_cache_ttl_seconds
        self._lock = threading.Lock()
        self._cache: dict[str, tuple[float, str]] = {}
        self._secrets_client = secrets_client
        self._ssm_client = ssm_client

    def _get_secrets_client(self) -> Any:
        if self._secrets_client is None:
            kwargs: dict[str, Any] = {"region_name": self.settings.aws_region}
            if self.settings.aws_endpoint_url:
                kwargs["endpoint_url"] = self.settings.aws_endpoint_url
            self._secrets_client = boto3.client("secretsmanager", **kwargs)
        return self._secrets_client

    def _get_ssm_client(self) -> Any:
        if self._ssm_client is None:
            kwargs: dict[str, Any] = {"region_name": self.settings.aws_region}
            if self.settings.aws_endpoint_url:
                kwargs["endpoint_url"] = self.settings.aws_endpoint_url
            self._ssm_client = boto3.client("ssm", **kwargs)
        return self._ssm_client

    def _get_cached(self, key: str) -> str | None:
        with self._lock:
            entry = self._cache.get(key)
            if not entry:
                return None
            expires_at, value = entry
            if time.monotonic() >= expires_at:
                del self._cache[key]
                return None
            return value

    def _set_cached(self, key: str, value: str) -> None:
        with self._lock:
            self._cache[key] = (time.monotonic() + self.ttl_seconds, value)

    def get_secret(self, secret_id: str, *, env_fallback: str | None = None) -> str:
        cache_key = f"sm:{secret_id}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached

        if env_fallback and os.getenv(env_fallback):
            val = os.environ[env_fallback]
            self._set_cached(cache_key, val)
            return val

        try:
            resp = self._get_secrets_client().get_secret_value(SecretId=secret_id)
            value = resp.get("SecretString", "")
        except ClientError as exc:
            raise ExternalServiceError(f"Failed to retrieve secret '{secret_id}'") from exc

        self._set_cached(cache_key, value)
        return value

    def get_secret_json(self, secret_id: str) -> dict[str, Any]:
        return json.loads(self.get_secret(secret_id))

    def get_parameter(self, name: str, *, decrypt: bool = True, env_fallback: str | None = None) -> str:
        cache_key = f"ssm:{name}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached

        if env_fallback and os.getenv(env_fallback):
            val = os.environ[env_fallback]
            self._set_cached(cache_key, val)
            return val

        try:
            resp = self._get_ssm_client().get_parameter(Name=name, WithDecryption=decrypt)
            value = resp["Parameter"]["Value"]
        except ClientError as exc:
            raise ExternalServiceError(f"Failed to retrieve parameter '{name}'") from exc

        self._set_cached(cache_key, value)
        return value

    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()
