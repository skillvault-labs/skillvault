"""Amazon Cognito JWT verification with JWKS caching and local dev guardrails."""

import json
import threading
import time
from typing import Any

import httpx
import jwt
from jwt.algorithms import RSAAlgorithm

from backend.core.config import Settings
from backend.core.exceptions import AuthenticationError
from backend.schemas.auth import AuthenticatedUser, TokenClaims
from backend.schemas.common import Role


class JWKSCache:
    """Thread-safe cache for Cognito JWKS public keys with forced-refresh support."""

    def __init__(self, jwks_url: str, *, ttl_seconds: int = 3600, http_client: httpx.Client | None = None) -> None:
        self.jwks_url = jwks_url
        self.ttl_seconds = ttl_seconds
        self._http_client = http_client
        self._lock = threading.Lock()
        self._keys: dict[str, Any] = {}
        self._fetched_at: float = 0.0

    def _fetch(self) -> dict[str, Any]:
        if self._http_client is not None:
            resp = self._http_client.get(self.jwks_url, timeout=5.0)
            resp.raise_for_status()
            jwks = resp.json()
        else:
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(self.jwks_url)
                resp.raise_for_status()
                jwks = resp.json()

        keys: dict[str, Any] = {}
        for jwk in jwks.get("keys", []):
            kid = jwk.get("kid")
            if kid and jwk.get("kty") == "RSA":
                keys[kid] = RSAAlgorithm.from_jwk(json.dumps(jwk))
        return keys

    def get_key(self, kid: str) -> Any:
        now = time.monotonic()
        with self._lock:
            expired = not self._keys or (now - self._fetched_at) >= self.ttl_seconds
            if not expired and kid in self._keys:
                return self._keys[kid]

        # Refresh on cache miss (handles key rotation) or expiry.
        try:
            refreshed = self._fetch()
        except Exception as exc:
            raise AuthenticationError("Unable to retrieve signing keys for token verification") from exc

        with self._lock:
            self._keys = refreshed
            self._fetched_at = time.monotonic()
            key = self._keys.get(kid)

        if key is None:
            raise AuthenticationError("Token signing key ID (kid) is not recognised")
        return key


def _map_groups_to_roles(groups: list[str]) -> list[Role]:
    """Map Cognito groups to SkillVault RBAC Role values (defaulting to candidate)."""
    roles: list[Role] = []
    for group in groups:
        normalized = group.strip().lower()
        try:
            role = Role(normalized)
        except ValueError:
            continue
        if role not in roles:
            roles.append(role)
    if not roles:
        roles.append(Role.CANDIDATE)
    return roles


class CognitoJWTVerifier:
    """Verifies Amazon Cognito RS256 access/ID tokens (or strict dev HS256 tokens)."""

    def __init__(self, settings: Settings, *, jwks_cache: JWKSCache | None = None) -> None:
        self.settings = settings
        self.jwks_cache = jwks_cache
        if self.jwks_cache is None and settings.auth_mode == "cognito" and settings.resolved_cognito_jwks_url:
            self.jwks_cache = JWKSCache(
                settings.resolved_cognito_jwks_url,
                ttl_seconds=settings.cognito_jwks_cache_ttl_seconds,
            )

    def verify(self, token: str) -> TokenClaims:
        """Verify JWT signature, expiration, issuer, audience/client_id, and token_use."""
        if not token or not isinstance(token, str):
            raise AuthenticationError("Missing bearer token")

        if self.settings.auth_mode == "dev":
            if self.settings.environment == "production":
                raise AuthenticationError("Dev auth mode is prohibited in production")
            return self._verify_dev_token(token)

        return self._verify_cognito_token(token)

    def _verify_dev_token(self, token: str) -> TokenClaims:
        if not self.settings.dev_jwt_secret:
            raise AuthenticationError("Dev JWT secret is not configured")
        try:
            payload = jwt.decode(
                token,
                self.settings.dev_jwt_secret,
                algorithms=["HS256"],
                options={"require": ["sub", "exp"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationError("Token has expired", error_code="TOKEN_EXPIRED") from exc
        except jwt.InvalidTokenError as exc:
            raise AuthenticationError("Invalid authentication token", error_code="INVALID_TOKEN") from exc

        return TokenClaims(
            sub=str(payload["sub"]),
            iss=str(payload.get("iss", "skillvault-dev")),
            token_use=str(payload.get("token_use", "access")),
            exp=int(payload["exp"]),
            iat=payload.get("iat"),
            client_id=payload.get("client_id"),
            aud=payload.get("aud"),
            email=payload.get("email"),
            username=payload.get("cognito:username") or payload.get("username"),
            groups=list(payload.get("cognito:groups", [])),
        )

    def _verify_cognito_token(self, token: str) -> TokenClaims:
        if self.jwks_cache is None or not self.settings.resolved_cognito_issuer:
            raise AuthenticationError("Cognito authentication is not configured")

        try:
            header = jwt.get_unverified_header(token)
        except jwt.InvalidTokenError as exc:
            raise AuthenticationError("Malformed authentication token", error_code="INVALID_TOKEN") from exc

        alg = header.get("alg")
        if alg != "RS256":
            raise AuthenticationError("Unsupported token signing algorithm", error_code="INVALID_TOKEN")

        kid = header.get("kid")
        if not kid:
            raise AuthenticationError("Token missing key ID header", error_code="INVALID_TOKEN")

        signing_key = self.jwks_cache.get_key(kid)

        try:
            payload = jwt.decode(
                token,
                signing_key,
                algorithms=["RS256"],
                issuer=self.settings.resolved_cognito_issuer,
                options={"verify_aud": False, "require": ["sub", "iss", "exp", "token_use"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationError("Token has expired", error_code="TOKEN_EXPIRED") from exc
        except jwt.InvalidIssuerError as exc:
            raise AuthenticationError("Invalid token issuer", error_code="INVALID_TOKEN") from exc
        except jwt.InvalidTokenError as exc:
            raise AuthenticationError("Invalid authentication token", error_code="INVALID_TOKEN") from exc

        token_use = payload.get("token_use")
        if token_use not in ("access", "id"):
            raise AuthenticationError("Unsupported Cognito token_use claim", error_code="INVALID_TOKEN")

        expected_client = self.settings.cognito_app_client_id
        if expected_client:
            if token_use == "access" and payload.get("client_id") != expected_client:
                raise AuthenticationError("Token client_id mismatch", error_code="INVALID_TOKEN")
            if token_use == "id" and payload.get("aud") != expected_client:
                raise AuthenticationError("Token audience mismatch", error_code="INVALID_TOKEN")

        return TokenClaims(
            sub=str(payload["sub"]),
            iss=str(payload["iss"]),
            token_use=str(token_use),
            exp=int(payload["exp"]),
            iat=payload.get("iat"),
            client_id=payload.get("client_id"),
            aud=payload.get("aud"),
            email=payload.get("email"),
            username=payload.get("cognito:username") or payload.get("username"),
            groups=list(payload.get("cognito:groups", [])),
        )

    def authenticate(self, token: str) -> AuthenticatedUser:
        """Verify token and return an AuthenticatedUser principal."""
        claims = self.verify(token)
        return AuthenticatedUser(
            user_id=claims.sub,
            email=claims.email,
            display_name=claims.username,
            roles=_map_groups_to_roles(claims.groups),
            token_use=claims.token_use,
        )
