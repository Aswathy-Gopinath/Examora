from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "Examora API"
    app_version: str = "0.1.0"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Supabase configuration (new publishable / secret key format).
    # Keep supabase_secret_key strictly on the backend; never expose it to clients.
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    supabase_secret_key: str = ""

    # Gemini Vision-Language Model API configuration (backend-only; never expose to frontend).
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    vlm_provider: str = "gemini"
    vlm_api_key: str = ""

    # Optional local binary paths for OCR and legacy .doc conversion.
    tesseract_cmd: str = ""
    libreoffice_cmd: str = ""

    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def allowed_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.allowed_origins.split(",")
            if origin.strip()
        ]

    @property
    def normalized_supabase_url(self) -> str:
        return self.supabase_url.strip().rstrip("/")

    @property
    def supabase_public_configured(self) -> bool:
        return bool(self.normalized_supabase_url and self.supabase_publishable_key.strip())

    @property
    def supabase_admin_configured(self) -> bool:
        return bool(self.normalized_supabase_url and self.supabase_secret_key.strip())

    @property
    def resolved_gemini_api_key(self) -> str:
        return (self.gemini_api_key or self.vlm_api_key).strip()

    @property
    def gemini_configured(self) -> bool:
        return bool(self.resolved_gemini_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
