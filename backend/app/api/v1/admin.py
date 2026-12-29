from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, require_roles
from app.schemas.auth import AdminUserItem
from app.services.users import list_all_users

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get(
    "/users",
    response_model=list[AdminUserItem],
    summary="List all user accounts (admin only)",
)
async def get_users(
    _current_user: AuthenticatedUser = Depends(require_roles("admin")),
) -> list[AdminUserItem]:
    """Return all user profiles for administrators."""
    return list_all_users()
