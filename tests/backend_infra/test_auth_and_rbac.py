"""Tests for Cognito RS256 JWT verification, RBAC, IDOR prevention, and share tokens."""

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import ValidationError as PydanticValidationError

from backend.auth.cognito import CognitoJWTVerifier
from backend.auth.share_tokens import (
    compute_expiry,
    generate_share_token,
    is_expired,
    verify_share_token_hash,
)
from backend.core.config import Settings
from backend.core.exceptions import AuthenticationError
from tests.backend_infra.conftest import StaticJWKSCache


def test_production_config_rejects_insecure_defaults():
    with pytest.raises(PydanticValidationError):
        Settings(environment="production", auth_mode="dev", dev_jwt_secret="secret")
    with pytest.raises(PydanticValidationError):
        Settings(
            environment="production",
            auth_mode="cognito",
            cognito_user_pool_id="us-east-1_PROD",
            cors_allowed_origins="*",
            cors_allow_credentials=True,
        )
    with pytest.raises(PydanticValidationError):
        Settings(
            environment="production",
            auth_mode="cognito",
            cognito_user_pool_id="us-east-1_PROD",
            debug=True,
        )


def test_cognito_rs256_verification_cases(test_settings, rsa_keypair, token_factory):
    verifier = CognitoJWTVerifier(test_settings, jwks_cache=StaticJWKSCache(rsa_keypair["jwks"]))

    valid = token_factory(sub="u-1", groups=["candidate", "admin"], token_use="access")
    user = verifier.authenticate(valid)
    assert user.user_id == "u-1"
    assert user.is_admin is True

    # Valid ID token with aud match
    id_tok = token_factory(sub="u-2", token_use="id", client_id="test-client-id")
    assert verifier.authenticate(id_tok).user_id == "u-2"

    # Expired token
    expired = token_factory(expires_in=-10)
    with pytest.raises(AuthenticationError, match="expired"):
        verifier.verify(expired)

    # Wrong issuer
    bad_iss = token_factory(issuer="https://evil.example.com/pool")
    with pytest.raises(AuthenticationError, match="issuer"):
        verifier.verify(bad_iss)

    # Wrong client_id
    bad_client = token_factory(client_id="wrong-client")
    with pytest.raises(AuthenticationError, match="client_id"):
        verifier.verify(bad_client)

    # Forged signature with different RSA key
    rogue_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    forged = token_factory(private_key=rogue_key)
    with pytest.raises(AuthenticationError, match="Invalid"):
        verifier.verify(forged)

    # Unknown kid
    bad_kid = token_factory(kid="unknown-kid")
    with pytest.raises(AuthenticationError, match="kid"):
        verifier.verify(bad_kid)


def test_rbac_and_idor_enforcement(client, token_factory):
    # Unauthenticated -> 401
    assert client.get("/api/v1/auth/me").status_code == 401

    cand_a = {"Authorization": f"Bearer {token_factory(sub='alice', groups=['candidate'])}"}
    cand_b = {"Authorization": f"Bearer {token_factory(sub='bob', groups=['candidate'])}"}
    admin = {"Authorization": f"Bearer {token_factory(sub='admin-1', groups=['admin'])}"}

    # Candidate cannot access admin endpoints -> 403
    assert client.get("/api/v1/admin/audit-logs", headers=cand_a).status_code == 403
    assert client.get("/api/v1/admin/audit-logs", headers=admin).status_code == 200

    # Alice imports a repo
    resp = client.post(
        "/api/v1/repositories/import",
        json={"repository_url": "https://github.com/skillvault-labs/skillvault"},
        headers=cand_a,
    )
    assert resp.status_code == 202
    repo_id = resp.json()["repository_id"]
    job_id = resp.json()["job_id"]

    # Bob cannot read/delete Alice's repository or job -> 403
    assert client.get(f"/api/v1/repositories/{repo_id}", headers=cand_b).status_code == 403
    assert client.delete(f"/api/v1/repositories/{repo_id}", headers=cand_b).status_code == 403
    assert client.get(f"/api/v1/jobs/{job_id}", headers=cand_b).status_code == 403
    assert client.get(f"/api/v1/analysis/{job_id}", headers=cand_b).status_code == 403

    # Admin can inspect Alice's repo and job -> 200
    assert client.get(f"/api/v1/repositories/{repo_id}", headers=admin).status_code == 200
    assert client.get(f"/api/v1/jobs/{job_id}", headers=admin).status_code == 200


def test_share_token_hashing_and_expiry():
    raw, digest = generate_share_token()
    assert raw.startswith("sv_")
    assert raw != digest
    assert verify_share_token_hash(raw, digest) is True
    assert verify_share_token_hash("sv_wrong", digest) is False

    future_iso, ttl = compute_expiry(7)
    assert ttl > 0
    assert is_expired(future_iso) is False
    assert is_expired("2020-01-01T00:00:00Z") is True
