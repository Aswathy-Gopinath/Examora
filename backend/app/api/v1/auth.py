from fastapi import APIRouter, Depends, status

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.auth import (
    ChangePasswordRequest,
    CurrentUserResponse,
    RegisterRequest,
    RegisterResponse,
)
from app.services.users import (
    change_own_password,
    get_current_user_details,
    register_user,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a faculty or student account",
)
async def register(payload: RegisterRequest) -> RegisterResponse:
    """Create an auth account and corresponding profile records. Admin self-signup is forbidden."""
    return register_user(payload)


@router.get(
    "/me",
    response_model=CurrentUserResponse,
    summary="Get authenticated user profile and role",
)
async def me(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> CurrentUserResponse:
    """Verify the Bearer JWT and return the authoritative user profile and role extension."""
    return get_current_user_details(current_user)


@router.post(
    "/change-password",
    summary="Change authenticated user's password",
)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, str]:
    """Update password securely and clear must_change_password server-side."""
    return change_own_password(current_user, payload.new_password)
