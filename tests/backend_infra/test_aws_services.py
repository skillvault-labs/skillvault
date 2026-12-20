"""Tests for S3 artifact store, EventBridge publisher, and Secrets/SSM provider."""

import pytest

from backend.core.exceptions import NotFoundError, ValidationError


def test_s3_upload_download_and_presigned_urls(container):
    key = container.s3.build_object_key("user-1", "exports", "../../evil report.json")
    assert key == "users/user-1/exports/evil_report.json"

    container.s3.put_json(key, {"score": 91.2, "skills": ["Python", "AWS"]})
    data = container.s3.get_json(key)
    assert data["score"] == 91.2

    dl_url = container.s3.generate_presigned_download_url(key, expires_in=300)
    assert "X-Amz-Signature" in dl_url or "Signature=" in dl_url

    ul_url = container.s3.generate_presigned_upload_url(key, expires_in=300)
    assert "skillvault-artifacts-test" in ul_url

    with pytest.raises(NotFoundError):
        container.s3.get_bytes("users/user-1/exports/missing.json")

    # Oversized upload rejected
    with pytest.raises(ValidationError):
        container.s3.put_bytes(key, b"x" * (container.settings.s3_max_upload_bytes + 1))

    container.s3.delete_object(key)


def test_event_publisher_emits_domain_event(container):
    event = container.events.publish(
        "portfolio.shared",
        owner_user_id="alice",
        resource_id="share-1",
        payload={"scope": "verified_skills"},
    )
    assert event.event_type == "portfolio.shared"
    assert event.source == "skillvault.backend"


def test_secrets_and_ssm_provider_with_caching(container, aws_env):
    aws_env["secrets"].create_secret(
        Name="skillvault/test/github",
        SecretString='{"token": "demo-token"}',
    )
    aws_env["ssm"].put_parameter(
        Name="/skillvault/test/feature-flag",
        Value="enabled",
        Type="SecureString",
    )

    secret = container.secrets.get_secret_json("skillvault/test/github")
    assert secret["token"] == "demo-token"
    # Second call hits cache
    assert container.secrets.get_secret_json("skillvault/test/github")["token"] == "demo-token"

    param = container.secrets.get_parameter("/skillvault/test/feature-flag")
    assert param == "enabled"
    container.secrets.clear_cache()
