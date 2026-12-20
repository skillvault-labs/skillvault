"""Centralized, validated configuration for SkillVault backend infrastructure."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven application configuration with production safety checks."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "SkillVault API"
    service_name: str = "skillvault-backend"
    version: str = "1.0.0"
    environment: Literal["local", "dev", "staging", "production"] = "local"
    debug: bool = False
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"
    public_base_url: str = "http://localhost:8000"

    # Security & CORS
    cors_allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    cors_allow_credentials: bool = True
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = Field(default=120, ge=1, le=10000)
    rate_limit_burst_per_10s: int = Field(default=30, ge=1, le=5000)
    github_webhook_secret: str | None = None
    hsts_enabled: bool = True
    max_request_body_bytes: int = Field(default=2 * 1024 * 1024, ge=1024)
    trust_forwarded_for: bool = False  # only enable behind a trusted proxy/ALB

    # Authentication (AWS Cognito)
    auth_mode: Literal["cognito", "dev"] = "cognito"
    cognito_user_pool_id: str | None = None
    cognito_app_client_id: str | None = None
    cognito_region: str | None = None
    cognito_jwks_url: str | None = None
    cognito_issuer: str | None = None
    cognito_jwks_cache_ttl_seconds: int = Field(default=3600, ge=60)
    dev_jwt_secret: str | None = None

    # AWS Common
    aws_region: str = "us-east-1"
    aws_endpoint_url: str | None = None

    # DynamoDB
    dynamodb_table_name: str = "SkillVaultTable"
    dynamodb_endpoint_url: str | None = None
    job_ttl_days: int = Field(default=30, ge=1, le=365)
    audit_ttl_days: int = Field(default=365, ge=30, le=3650)

    # SQS Asynchronous Jobs
    sqs_job_queue_url: str | None = None
    sqs_dlq_url: str | None = None
    sqs_endpoint_url: str | None = None
    sqs_visibility_timeout_seconds: int = Field(default=600, ge=10, le=43200)
    job_max_attempts: int = Field(default=3, ge=1, le=10)
    worker_max_concurrency: int = Field(default=4, ge=1, le=64)

    # S3 Artifacts
    s3_artifacts_bucket: str | None = None
    s3_endpoint_url: str | None = None
    s3_kms_key_id: str | None = None
    s3_presigned_url_ttl_seconds: int = Field(default=900, ge=60, le=3600)
    s3_max_upload_bytes: int = Field(default=10 * 1024 * 1024, ge=1024)

    # EventBridge / SNS
    event_bus_name: str | None = None
    sns_notifications_topic_arn: str | None = None
    events_enabled: bool = False

    # Secrets Manager / SSM
    secrets_cache_ttl_seconds: int = Field(default=300, ge=10)

    # Bedrock Mantle / Strands AI Intelligence (coordinated with Member 2)
    # AWS_BEARER_TOKEN_BEDROCK must be supplied securely at runtime (never committed).
    bedrock_api_mode: Literal["mantle", "converse"] = "mantle"
    bedrock_model_id: str = "openai.gpt-oss-120b"
    bedrock_read_timeout: float = Field(default=240.0, ge=10.0, le=600.0)
    bedrock_max_tokens: int = Field(default=4096, ge=256, le=32768)
    bedrock_temperature: float = Field(default=0.1, ge=0.0, le=1.0)

    # Observability
    metrics_namespace: str = "SkillVault/Backend"
    enable_emf_metrics: bool = True

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS allowlist into clean origins."""
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]

    @property
    def resolved_cognito_region(self) -> str:
        return self.cognito_region or self.aws_region

    @property
    def resolved_cognito_issuer(self) -> str | None:
        if self.cognito_issuer:
            return self.cognito_issuer.rstrip("/")
        if self.cognito_user_pool_id:
            return (
                f"https://cognito-idp.{self.resolved_cognito_region}.amazonaws.com/"
                f"{self.cognito_user_pool_id}"
            )
        return None

    @property
    def resolved_cognito_jwks_url(self) -> str | None:
        if self.cognito_jwks_url:
            return self.cognito_jwks_url
        issuer = self.resolved_cognito_issuer
        if issuer:
            return f"{issuer}/.well-known/jwks.json"
        return None

    @model_validator(mode="after")
    def _enforce_production_guardrails(self) -> "Settings":
        """Fail fast on insecure misconfigurations in staging or production."""
        if self.environment == "production":
            if self.debug:
                raise ValueError("DEBUG must be False in production")
            if self.auth_mode != "cognito":
                raise ValueError("AUTH_MODE must be 'cognito' in production")
            if not self.cognito_user_pool_id and not self.cognito_issuer:
                raise ValueError("Cognito user pool configuration is required in production")
            if "*" in self.cors_origins_list and self.cors_allow_credentials:
                raise ValueError(
                    "Wildcard CORS origin ('*') cannot be combined with allow_credentials=True in production"
                )
        if self.auth_mode == "dev" and not self.dev_jwt_secret:
            raise ValueError("DEV_JWT_SECRET must be set when AUTH_MODE=dev")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()
