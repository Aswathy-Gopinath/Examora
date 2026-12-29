from functools import lru_cache

from supabase import Client, ClientOptions, create_client

from app.core.config import get_settings


class SupabaseConfigError(RuntimeError):
    """Raised when required Supabase environment variables are missing or invalid."""


def _validate_supabase_url(url: str) -> str:
    if not url:
        raise SupabaseConfigError(
            "Missing SUPABASE_URL environment variable in backend/.env."
        )
    if "/rest/v1" in url:
        raise SupabaseConfigError(
            "SUPABASE_URL must be the project base URL (https://<project-ref>.supabase.co) without /rest/v1/."
        )
    return url


@lru_cache
def get_supabase_client() -> Client:
    """Return a cached Supabase client using the public/publishable key (RLS-scoped)."""
    settings = get_settings()
    url = _validate_supabase_url(settings.normalized_supabase_url)
    key = settings.supabase_publishable_key.strip()
    if not key:
        raise SupabaseConfigError(
            "Missing SUPABASE_PUBLISHABLE_KEY environment variable in backend/.env."
        )
    return create_client(url, key)


def get_supabase_user_client(access_token: str) -> Client:
    """Return a per-request Supabase client scoped to the caller's JWT (RLS-enforced)."""
    settings = get_settings()
    url = _validate_supabase_url(settings.normalized_supabase_url)
    key = settings.supabase_publishable_key.strip()
    if not key:
        raise SupabaseConfigError(
            "Missing SUPABASE_PUBLISHABLE_KEY environment variable in backend/.env."
        )
    options = ClientOptions(headers={"Authorization": f"Bearer {access_token}"})
    return create_client(url, key, options=options)


@lru_cache
def get_supabase_admin_client() -> Client:
    """Return a cached Supabase admin client using the backend-only secret key.

    Use strictly for privileged server-side operations (e.g. faculty-created
    student accounts). Never expose this key or client behavior to frontend clients.
    """
    settings = get_settings()
    url = _validate_supabase_url(settings.normalized_supabase_url)
    key = settings.supabase_secret_key.strip()
    if not key:
        raise SupabaseConfigError(
            "Missing SUPABASE_SECRET_KEY environment variable in backend/.env. "
            "Add your Supabase secret key locally on the backend."
        )
    return create_client(url, key)
