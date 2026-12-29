from dataclasses import dataclass
from typing import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from postgrest.exceptions import APIError as PostgrestAPIError
from supabase_auth.errors import AuthApiError

from app.core.config import get_settings
from app.db.supabase import (
    SupabaseConfigError,
    get_supabase_admin_client,
    get_supabase_client,
    get_supabase_user_client,
)
from app.schemas.auth import ProfileSummary, UserRole

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    id: str
    email: str
    role: UserRole
    access_token: str
    profile: ProfileSummary


def _fetch_profile(user_id: str, access_token: str) -> dict | None:
    """Fetch authoritative user profile from public.profiles.

    Uses the backend-only admin client when configured; otherwise falls back to
    an RLS-scoped client authenticated with the caller's own verified JWT.
    """
    settings = get_settings()
    if settings.supabase_admin_configured:
        client = get_supabase_admin_client()
    else:
        client = get_supabase_user_client(access_token)

    try:
        response = (
            client.table("profiles")
            .select("id,role,full_name,email,phone,is_active,must_change_password,created_by,created_at")
            .eq("id", user_id)
            .maybe_single()
            .execute()
        )
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load user profile from database.",
        ) from exc

    return response.data if response and response.data else None


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedUser:
    """Verify the Supabase Bearer JWT and return the authoritative user + role."""
    if not credentials or credentials.scheme.lower() != "bearer" or not credentials.credentials.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials.strip()

    try:
        auth_client = get_supabase_client()
    except SupabaseConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    try:
        user_response = auth_client.auth.get_user(token)
    except AuthApiError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unable to verify authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    auth_user = getattr(user_response, "user", None)
    if not auth_user or not getattr(auth_user, "id", None):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    profile_row = _fetch_profile(auth_user.id, token)
    if not profile_row:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User profile not found. Complete registration or contact faculty.",
        )

    if not profile_row.get("is_active", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated. Contact your faculty or administrator.",
        )

    profile = ProfileSummary(**profile_row)
    return AuthenticatedUser(
        id=profile.id,
        email=profile.email,
        role=profile.role,
        access_token=token,
        profile=profile,
    )


def require_roles(*allowed_roles: UserRole) -> Callable:
    """FastAPI dependency enforcing authoritative server-side RBAC."""

    async def _role_guard(
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
        return current_user

    return _role_guard
