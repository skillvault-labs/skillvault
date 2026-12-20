"""Authenticated user identity and profile management routes."""

from fastapi import APIRouter, Depends, Request

from backend.api.deps import ServiceContainer, get_container
from backend.auth.rbac import get_current_user, permissions_for_roles
from backend.schemas.auth import AuthenticatedUser, AuthMeResponse, UserProfile, UserUpdateRequest

router = APIRouter(prefix="/api/v1", tags=["auth"])


def _ensure_profile(container: ServiceContainer, user: AuthenticatedUser) -> UserProfile:
    profile = container.users.get(user.user_id)
    if profile is None:
        profile = UserProfile(
            user_id=user.user_id,
            email=user.email,
            display_name=user.display_name or "",
            roles=user.roles,
        )
        container.users.upsert(profile)
    return profile


@router.get("/auth/me", response_model=AuthMeResponse)
def auth_me(
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> AuthMeResponse:
    """Return authenticated user profile, Cognito roles, and effective permissions."""
    profile = _ensure_profile(container, user)
    return AuthMeResponse(
        user=profile,
        roles=user.roles,
        permissions=permissions_for_roles(user.roles),
    )


@router.get("/users/me", response_model=UserProfile)
def get_my_profile(
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> UserProfile:
    return _ensure_profile(container, user)


@router.patch("/users/me", response_model=UserProfile)
def update_my_profile(
    payload: UserUpdateRequest,
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    container: ServiceContainer = Depends(get_container),
) -> UserProfile:
    profile = _ensure_profile(container, user)
    expected_version = profile.version
    if payload.display_name is not None:
        profile.display_name = payload.display_name
    if payload.headline is not None:
        profile.headline = payload.headline
    if payload.github_username is not None:
        profile.github_username = payload.github_username
    saved = container.users.save_with_version(profile, expected_version)
    container.record_audit(
        actor_user_id=user.user_id,
        action="user.profile.update",
        resource_type="user",
        resource_id=user.user_id,
        ip_address=request.client.host if request.client else None,
    )
    return saved
