from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, require_roles
from app.schemas.dashboard import (
    StudentDashboardResponse,
    UpdateAccessibilityPreferencesRequest,
    UpdateStudentProfileRequest,
)
from app.services.dashboard import (
    get_student_dashboard,
    update_student_accessibility_preferences,
    update_student_personal_profile,
)

router = APIRouter(prefix="/student", tags=["student"])


@router.get(
    "/dashboard",
    response_model=StudentDashboardResponse,
    summary="Get authenticated student dashboard",
)
async def student_dashboard(
    current_user: AuthenticatedUser = Depends(require_roles("student")),
) -> StudentDashboardResponse:
    """Return assigned, upcoming, available, and completed exams plus published results."""
    return get_student_dashboard(current_user)


@router.patch(
    "/profile",
    summary="Update student personal profile fields",
)
async def patch_student_profile(
    payload: UpdateStudentProfileRequest,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
) -> dict:
    """Update only permitted personal details (full_name, phone) for the current student."""
    return update_student_personal_profile(current_user, payload)


@router.put(
    "/accessibility",
    summary="Update student accessibility preferences",
)
async def put_student_accessibility(
    payload: UpdateAccessibilityPreferencesRequest,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
) -> dict:
    """Persist accessibility preferences to student_accessibility_profiles."""
    return update_student_accessibility_preferences(current_user, payload)
