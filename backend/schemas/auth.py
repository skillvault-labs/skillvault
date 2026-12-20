"""Authentication, authorisation, and user profile schemas."""

from pydantic import BaseModel, ConfigDict, Field

from backend.schemas.common import Role, utc_now_iso


class TokenClaims(BaseModel):
    """Validated JWT claims extracted from an Amazon Cognito access or ID token."""

    sub: str
    iss: str
    token_use: str
    exp: int
    iat: int | None = None
    client_id: str | None = None
    aud: str | None = None
    email: str | None = None
    username: str | None = None
    groups: list[str] = Field(default_factory=list)


class AuthenticatedUser(BaseModel):
    """Authenticated caller identity injected into FastAPI route handlers."""

    user_id: str = Field(..., description="Stable Cognito subject identifier (sub)")
    email: str | None = None
    display_name: str | None = None
    roles: list[Role] = Field(default_factory=lambda: [Role.CANDIDATE])
    token_use: str = "access"
    is_service_account: bool = False

    def has_role(self, role: Role) -> bool:
        """Return True if the user possesses the specified role."""
        return role in self.roles

    @property
    def is_admin(self) -> bool:
        """Return True if the user has the admin role."""
        return Role.ADMIN in self.roles


class UserProfile(BaseModel):
    """Persistent user profile stored in DynamoDB."""

    user_id: str
    email: str | None = None
    display_name: str = ""
    headline: str = ""
    github_username: str | None = None
    roles: list[Role] = Field(default_factory=lambda: [Role.CANDIDATE])
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)
    version: int = 1


class UserUpdateRequest(BaseModel):
    """Fields a user may update on their own profile."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    headline: str | None = Field(default=None, max_length=240)
    github_username: str | None = Field(default=None, pattern=r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")


class AuthMeResponse(BaseModel):
    """Response for GET /api/v1/auth/me."""

    user: UserProfile
    roles: list[Role]
    permissions: list[str]
