from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.accessibility import router as accessibility_router
from app.api.v1.admin import router as admin_router
from app.api.v1.auth import router as auth_router
from app.api.v1.exams import router as exams_router
from app.api.v1.faculty import router as faculty_router
from app.api.v1.health import router as health_router
from app.api.v1.ingestion import router as ingestion_router
from app.api.v1.student import router as student_router
from app.api.v1.vision import router as vision_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Expose health check both at root and under the versioned API prefix.
    application.include_router(health_router)
    application.include_router(health_router, prefix=settings.api_v1_prefix)

    # Authentication & user management routers.
    application.include_router(auth_router, prefix=settings.api_v1_prefix)
    application.include_router(student_router, prefix=settings.api_v1_prefix)
    application.include_router(faculty_router, prefix=settings.api_v1_prefix)
    application.include_router(vision_router, prefix=settings.api_v1_prefix)
    application.include_router(accessibility_router, prefix=settings.api_v1_prefix)
    application.include_router(ingestion_router, prefix=settings.api_v1_prefix)
    application.include_router(exams_router, prefix=settings.api_v1_prefix)
    application.include_router(admin_router, prefix=settings.api_v1_prefix)

    @application.get("/", tags=["root"])
    async def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "health": f"{settings.api_v1_prefix}/health",
        }

    return application


app = create_app()
