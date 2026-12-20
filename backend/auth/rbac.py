"""Role-Based Access Control (RBAC) and object-level ownership dependencies."""

from collections.abc import Callable

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.auth.cognito import CognitoJWTVerifier
from backend.core.exceptions import AuthenticationError, AuthorizationError
from backend.core.logging import set_user_context
from backend.schemas.auth import AuthenticatedUser
from backend.schemas.common import Role

_bearer_scheme = HTTPBearer(auto_error=False)

ROLE_PERMISSIONS: dict[Role, frozenset[str]] = {
    Role.CANDIDATE: frozenset(
        {
            "profile:read",
            "profile:write",
            "repository:import",
            "repository:read:own",
            "repository:delete:own",
            "job:read:own",
            "job:cancel:own",
            "job:retry:own",
            "assessment:write:own",
            "assessment:read:own",
            "interview:write:own",
            "interview:read:own",
            "portfolio:read:own",
            "portfolio:share:own",
            "portfolio:export:own",
        }
    ),
    Role.RECRUITER: frozenset(
        {
            "profile:read",
            "profile:write",
            "portfolio:read:shared",
        }
    ),
    Role.ADMIN: frozenset(
        {
            "profile:read",
            "profile:write",
            "repository:read:any",
            "repository:delete:any",
            "job:read:any",
            "job:cancel:any",
            "job:retry:any",
            "job:dlq:read",
            "audit:read",
            "metrics:read",
            "portfolio:read:any",
        }
    ),
}


def permissions_for_roles(roles: list[Role]) -> list[str]:
    """Return sorted union of permissions granted to a user's roles."""
    perms: set[str] = set()
    for role in roles:
        perms.update(ROLE_PERMISSIONS.get(role, frozenset()))
    return sorted(perms)


def get_jwt_verifier(request: Request) -> CognitoJWTVerifier:
    verifier = getattr(request.app.state, "jwt_verifier", None)
    if verifier is None:
        raise AuthenticationError("Authentication verifier is not initialized")
    return verifier


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    verifier: CognitoJWTVerifier = Depends(get_jwt_verifier),
) -> AuthenticatedUser:
    """Authenticate the caller via Bearer JWT and attach user context to logs."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Bearer authentication token required")

    user = verifier.authenticate(credentials.credentials)
    request.state.user = user
    request.state.rate_limit_subject = user.user_id
    set_user_context(user.user_id)
    return user


def get_optional_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    verifier: CognitoJWTVerifier = Depends(get_jwt_verifier),
) -> AuthenticatedUser | None:
    """Authenticate if a Bearer token is supplied; otherwise return None."""
    if credentials is None:
        return None
    if credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Invalid authorization scheme")
    user = verifier.authenticate(credentials.credentials)
    request.state.user = user
    request.state.rate_limit_subject = user.user_id
    set_user_context(user.user_id)
    return user


def require_roles(*allowed_roles: Role) -> Callable[..., AuthenticatedUser]:
    """FastAPI dependency enforcing that the caller holds at least one allowed role."""
    allowed = set(allowed_roles)

    def _dependency(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if not any(role in allowed for role in user.roles):
            raise AuthorizationError("Insufficient permissions for this resource")
        return user

    return _dependency


def require_owner_or_admin(resource_owner_id: str, user: AuthenticatedUser) -> None:
    """Enforce object-level ownership (prevents cross-user IDOR access)."""
    if user.is_admin:
        return
    if resource_owner_id != user.user_id:
        raise AuthorizationError("You do not have permission to access this resource")
