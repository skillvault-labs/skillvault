"""Admin-only audit log and dead-letter queue inspection endpoints."""

from fastapi import APIRouter, Depends, Query

from backend.api.deps import ServiceContainer, get_container
from backend.auth.rbac import require_roles
from backend.schemas.audit import AuditLogEntry
from backend.schemas.auth import AuthenticatedUser
from backend.schemas.common import PaginatedResponse, Role

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/audit-logs", response_model=PaginatedResponse[AuditLogEntry])
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=100),
    cursor: str | None = Query(default=None),
    _: AuthenticatedUser = Depends(require_roles(Role.ADMIN)),
    container: ServiceContainer = Depends(get_container),
) -> PaginatedResponse[AuditLogEntry]:
    items, next_cursor = container.audit_logs.list_recent(limit=limit, cursor=cursor)
    return PaginatedResponse(items=items, next_cursor=next_cursor, count=len(items))


@router.get("/jobs/dlq")
def inspect_dead_letter_queue(
    max_messages: int = Query(default=10, ge=1, le=10),
    _: AuthenticatedUser = Depends(require_roles(Role.ADMIN)),
    container: ServiceContainer = Depends(get_container),
) -> dict:
    messages = container.queue.peek_dlq(max_messages=max_messages)
    return {"count": len(messages), "messages": messages}
