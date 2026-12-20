"""Shared pytest fixtures for SkillVault backend infrastructure tests."""

import json
import time
import uuid
from collections.abc import Generator
from typing import Any

import boto3
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from jwt.algorithms import RSAAlgorithm
from moto import mock_aws

from backend.api.deps import ServiceContainer, build_container
from backend.app import create_app
from backend.auth.cognito import CognitoJWTVerifier, JWKSCache
from backend.aws.events import EventPublisher
from backend.aws.s3 import S3ArtifactStore
from backend.aws.secrets import SecretsProvider
from backend.core.config import Settings
from backend.db.dynamodb import DynamoDBClient, table_schema_definition
from backend.jobs.queue import JobQueue


class StaticJWKSCache(JWKSCache):
    """In-memory JWKS cache backed by a real RSA test keypair."""

    def __init__(self, jwks: dict[str, Any]) -> None:
        super().__init__("https://example.invalid/.well-known/jwks.json", ttl_seconds=3600)
        self._jwks = jwks

    def _fetch(self) -> dict[str, Any]:
        keys: dict[str, Any] = {}
        for jwk in self._jwks.get("keys", []):
            kid = jwk.get("kid")
            if kid and jwk.get("kty") == "RSA":
                keys[kid] = RSAAlgorithm.from_jwk(json.dumps(jwk))
        return keys


@pytest.fixture(scope="session")
def rsa_keypair() -> dict[str, Any]:
    """Generate a real 2048-bit RSA keypair and JWKS payload for Cognito JWT tests."""
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    jwk = json.loads(RSAAlgorithm.to_jwk(public_key))
    jwk["kid"] = "test-kid-1"
    jwk["use"] = "sig"
    jwk["alg"] = "RS256"
    return {
        "private_key": private_key,
        "public_key": public_key,
        "kid": "test-kid-1",
        "jwks": {"keys": [jwk]},
    }


@pytest.fixture()
def token_factory(rsa_keypair: dict[str, Any]):
    """Build signed RS256 Cognito-style JWTs."""

    def _make_token(
        *,
        sub: str = "user-candidate-1",
        groups: list[str] | None = None,
        token_use: str = "access",
        client_id: str = "test-client-id",
        issuer: str = "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_TESTPOOL",
        email: str = "candidate@skillvault.dev",
        username: str = "shreyas",
        expires_in: int = 3600,
        kid: str | None = None,
        private_key: Any | None = None,
    ) -> str:
        now = int(time.time())
        payload: dict[str, Any] = {
            "sub": sub,
            "iss": issuer,
            "token_use": token_use,
            "iat": now,
            "exp": now + expires_in,
            "email": email,
            "cognito:username": username,
            "cognito:groups": groups if groups is not None else ["candidate"],
        }
        if token_use == "access":
            payload["client_id"] = client_id
        else:
            payload["aud"] = client_id
        return jwt.encode(
            payload,
            private_key or rsa_keypair["private_key"],
            algorithm="RS256",
            headers={"kid": kid or rsa_keypair["kid"]},
        )

    return _make_token


@pytest.fixture()
def aws_env(monkeypatch: pytest.MonkeyPatch) -> Generator[dict[str, Any], None, None]:
    """Spin up mocked AWS services (DynamoDB, SQS+DLQ, S3, EventBridge, Secrets, SSM)."""
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SECURITY_TOKEN", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")

    with mock_aws():
        ddb_res = boto3.resource("dynamodb", region_name="us-east-1")
        table_name = f"SkillVaultTable-{uuid.uuid4().hex[:8]}"
        table = ddb_res.create_table(**table_schema_definition(table_name))
        table.wait_until_exists()

        sqs = boto3.client("sqs", region_name="us-east-1")
        dlq_url = sqs.create_queue(QueueName="skillvault-jobs-dlq")["QueueUrl"]
        dlq_arn = sqs.get_queue_attributes(QueueUrl=dlq_url, AttributeNames=["QueueArn"])[
            "Attributes"
        ]["QueueArn"]
        queue_url = sqs.create_queue(
            QueueName="skillvault-jobs",
            Attributes={
                "RedrivePolicy": json.dumps(
                    {"deadLetterTargetArn": dlq_arn, "maxReceiveCount": "3"}
                )
            },
        )["QueueUrl"]

        s3 = boto3.client("s3", region_name="us-east-1")
        bucket = "skillvault-artifacts-test"
        s3.create_bucket(Bucket=bucket)

        events = boto3.client("events", region_name="us-east-1")
        bus_name = "skillvault-events-test"
        events.create_event_bus(Name=bus_name)

        secrets = boto3.client("secretsmanager", region_name="us-east-1")
        ssm = boto3.client("ssm", region_name="us-east-1")

        yield {
            "table_name": table_name,
            "table": table,
            "sqs": sqs,
            "queue_url": queue_url,
            "dlq_url": dlq_url,
            "s3": s3,
            "bucket": bucket,
            "events": events,
            "bus_name": bus_name,
            "secrets": secrets,
            "ssm": ssm,
        }


@pytest.fixture()
def test_settings(aws_env: dict[str, Any]) -> Settings:
    return Settings(
        environment="dev",
        auth_mode="cognito",
        cognito_user_pool_id="us-east-1_TESTPOOL",
        cognito_app_client_id="test-client-id",
        cognito_region="us-east-1",
        aws_region="us-east-1",
        dynamodb_table_name=aws_env["table_name"],
        sqs_job_queue_url=aws_env["queue_url"],
        sqs_dlq_url=aws_env["dlq_url"],
        s3_artifacts_bucket=aws_env["bucket"],
        event_bus_name=aws_env["bus_name"],
        events_enabled=True,
        github_webhook_secret="whsec_test_secret_12345",
        cors_allowed_origins="https://app.skillvault.dev,http://localhost:3000",
        rate_limit_enabled=True,
        rate_limit_requests_per_minute=200,
        rate_limit_burst_per_10s=100,
        enable_emf_metrics=False,
    )


@pytest.fixture()
def container(test_settings: Settings, aws_env: dict[str, Any]) -> ServiceContainer:
    return build_container(
        test_settings,
        db_client=DynamoDBClient(test_settings, table=aws_env["table"]),
        queue=JobQueue(test_settings, client=aws_env["sqs"]),
        events=EventPublisher(test_settings, events_client=aws_env["events"]),
        s3=S3ArtifactStore(test_settings, client=aws_env["s3"]),
        secrets=SecretsProvider(
            test_settings,
            secrets_client=aws_env["secrets"],
            ssm_client=aws_env["ssm"],
        ),
    )


@pytest.fixture()
def app(
    test_settings: Settings, container: ServiceContainer, rsa_keypair: dict[str, Any]
) -> FastAPI:
    verifier = CognitoJWTVerifier(
        test_settings,
        jwks_cache=StaticJWKSCache(rsa_keypair["jwks"]),
    )
    return create_app(settings=test_settings, container=container, jwt_verifier=verifier)


@pytest.fixture()
def client(app: FastAPI) -> TestClient:
    return TestClient(app)
