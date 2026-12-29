from fastapi import APIRouter, Depends, Query, status

from app.core.security import AuthenticatedUser, require_roles
from app.schemas.auth import (
    FacultyCreateStudentRequest,
    ManagedStudentItem,
    ProvisionedStudentResponse,
    ResetPasswordResponse,
)
from app.schemas.dashboard import (
    FacultyDashboardResponse,
    UpdateFacultyProfileRequest,
)
from app.schemas.student_mgmt import (
    CourseItem,
    CreateCourseRequest,
    CreateSubjectRequest,
    StudentDetailResponse,
    SubjectItem,
    UpdateManagedStudentRequest,
)
from app.services.dashboard import get_faculty_dashboard, update_faculty_profile
from app.services.student_mgmt import (
    create_faculty_course,
    create_faculty_subject,
    get_managed_student_detail,
    list_faculty_courses,
    list_faculty_subjects,
    update_managed_student,
)
from app.services.users import (
    list_managed_students,
    provision_student_by_faculty,
    reset_student_password,
    toggle_student_active,
)

router = APIRouter(prefix="/faculty", tags=["faculty"])


@router.get(
    "/dashboard",
    response_model=FacultyDashboardResponse,
    summary="Get authenticated faculty dashboard summary",
)
async def faculty_dashboard(
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> FacultyDashboardResponse:
    """Return real DB statistics, upcoming exams, and recent student submissions."""
    return get_faculty_dashboard(current_user)


@router.patch(
    "/profile",
    summary="Update authenticated faculty personal and department profile",
)
async def patch_faculty_profile(
    payload: UpdateFacultyProfileRequest,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> dict:
    """Update permitted personal, academic, and department fields."""
    return update_faculty_profile(current_user, payload)


@router.get(
    "/courses",
    response_model=list[CourseItem],
    summary="List courses available to current faculty",
)
async def get_courses(
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> list[CourseItem]:
    return list_faculty_courses(current_user)


@router.post(
    "/courses",
    response_model=CourseItem,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new course/class",
)
async def create_course(
    payload: CreateCourseRequest,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> CourseItem:
    return create_faculty_course(current_user, payload)


@router.get(
    "/subjects",
    response_model=list[SubjectItem],
    summary="List subjects owned by current faculty",
)
async def get_subjects(
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> list[SubjectItem]:
    return list_faculty_subjects(current_user)


@router.post(
    "/subjects",
    response_model=SubjectItem,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new subject owned by current faculty",
)
async def create_subject(
    payload: CreateSubjectRequest,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> SubjectItem:
    return create_faculty_subject(current_user, payload)


@router.get(
    "/students",
    response_model=list[ManagedStudentItem],
    summary="List, search, and filter students managed by current faculty",
)
async def get_students(
    search: str | None = Query(default=None, max_length=120),
    course_id: str | None = Query(default=None),
    semester: str | None = Query(default=None, max_length=40),
    section: str | None = Query(default=None, max_length=40),
    is_active: bool | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> list[ManagedStudentItem]:
    """Return students linked to the authenticated faculty member (or all for admin)."""
    return list_managed_students(
        current_user,
        search=search,
        course_id=course_id,
        semester=semester,
        section=section,
        is_active=is_active,
    )


@router.post(
    "/students",
    response_model=ProvisionedStudentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Provision a new student account",
)
async def create_student(
    payload: FacultyCreateStudentRequest,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ProvisionedStudentResponse:
    """Create a student account with must_change_password=True and setup instructions."""
    return provision_student_by_faculty(current_user, payload)


@router.get(
    "/students/{student_id}",
    response_model=StudentDetailResponse,
    summary="View individual linked student profile and accessibility requirements",
)
async def get_student_detail(
    student_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> StudentDetailResponse:
    return get_managed_student_detail(current_user, student_id)


@router.patch(
    "/students/{student_id}",
    response_model=StudentDetailResponse,
    summary="Edit permitted details for a linked student",
)
async def patch_student(
    student_id: str,
    payload: UpdateManagedStudentRequest,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> StudentDetailResponse:
    return update_managed_student(current_user, student_id, payload)


@router.post(
    "/students/{student_id}/reset-password",
    response_model=ResetPasswordResponse,
    summary="Reset a linked student's temporary password",
)
async def reset_password(
    student_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> ResetPasswordResponse:
    """Issue a new one-time temporary password for a linked student account."""
    return reset_student_password(current_user, student_id)


@router.post(
    "/students/{student_id}/toggle-active",
    summary="Activate or deactivate a linked student account",
)
async def toggle_active(
    student_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> dict[str, object]:
    """Toggle is_active for an authorized student account."""
    return toggle_student_active(current_user, student_id)
