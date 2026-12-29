from fastapi import HTTPException, status
from postgrest.exceptions import APIError as PostgrestAPIError

from app.core.config import get_settings
from app.core.security import AuthenticatedUser
from app.db.supabase import get_supabase_admin_client, get_supabase_user_client
from app.schemas.student_mgmt import (
    CourseItem,
    CreateCourseRequest,
    CreateSubjectRequest,
    StudentDetailResponse,
    SubjectItem,
    UpdateManagedStudentRequest,
)
from app.services.users import _assert_faculty_linked, _build_accessibility_row


def _get_db_client(current_user: AuthenticatedUser):
    settings = get_settings()
    if settings.supabase_admin_configured:
        return get_supabase_admin_client()
    return get_supabase_user_client(current_user.access_token)


def list_faculty_courses(current_user: AuthenticatedUser) -> list[CourseItem]:
    """List courses created by current faculty or linked to their subjects (all for admin)."""
    client = _get_db_client(current_user)
    try:
        if current_user.role == "admin":
            res = client.table("courses").select("id,code,name,academic_year,description").order("name").execute()
            return [CourseItem(**r) for r in (res.data or [])]

        created_res = (
            client.table("courses")
            .select("id,code,name,academic_year,description")
            .eq("created_by", current_user.id)
            .execute()
        )
        courses_by_id = {r["id"]: r for r in (created_res.data or [])}

        sub_res = (
            client.table("subjects")
            .select("course_id")
            .eq("faculty_id", current_user.id)
            .execute()
        )
        extra_ids = [
            r["course_id"]
            for r in (sub_res.data or [])
            if r.get("course_id") and r["course_id"] not in courses_by_id
        ]
        if extra_ids:
            extra_res = (
                client.table("courses")
                .select("id,code,name,academic_year,description")
                .in_("id", extra_ids)
                .execute()
            )
            for r in extra_res.data or []:
                courses_by_id[r["id"]] = r
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load courses.",
        ) from exc

    rows = sorted(courses_by_id.values(), key=lambda r: r.get("name", "").lower())
    return [CourseItem(**r) for r in rows]


def create_faculty_course(
    current_user: AuthenticatedUser,
    payload: CreateCourseRequest,
) -> CourseItem:
    """Create a course owned by the authenticated faculty member."""
    client = _get_db_client(current_user)
    try:
        existing = (
            client.table("courses")
            .select("id")
            .eq("code", payload.code)
            .maybe_single()
            .execute()
        )
        if existing and existing.data:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A course with this code already exists.",
            )

        res = (
            client.table("courses")
            .insert(
                {
                    "code": payload.code,
                    "name": payload.name,
                    "academic_year": payload.academic_year,
                    "description": payload.description,
                    "created_by": current_user.id,
                }
            )
            .execute()
        )
    except HTTPException:
        raise
    except PostgrestAPIError as exc:
        if "23505" in str(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A course with this code already exists.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create course.",
        ) from exc

    row = (res.data or [None])[0]
    if not row:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Course was not returned after creation.",
        )
    return CourseItem(**row)


def list_faculty_subjects(current_user: AuthenticatedUser) -> list[SubjectItem]:
    """List subjects owned by the authenticated faculty member (all for admin)."""
    client = _get_db_client(current_user)
    try:
        query = client.table("subjects").select("id,course_id,code,name,description").order("name")
        if current_user.role != "admin":
            query = query.eq("faculty_id", current_user.id)
        res = query.execute()
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load subjects.",
        ) from exc

    return [SubjectItem(**r) for r in (res.data or [])]


def create_faculty_subject(
    current_user: AuthenticatedUser,
    payload: CreateSubjectRequest,
) -> SubjectItem:
    """Create a subject owned by the authenticated faculty member."""
    client = _get_db_client(current_user)
    try:
        if payload.course_id:
            course = (
                client.table("courses")
                .select("id")
                .eq("id", payload.course_id)
                .maybe_single()
                .execute()
            )
            if not course or not course.data:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Selected course not found.",
                )

        res = (
            client.table("subjects")
            .insert(
                {
                    "course_id": payload.course_id,
                    "faculty_id": current_user.id,
                    "code": payload.code,
                    "name": payload.name,
                    "description": payload.description,
                }
            )
            .execute()
        )
    except HTTPException:
        raise
    except PostgrestAPIError as exc:
        if "23505" in str(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already have a subject with this code.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create subject.",
        ) from exc

    row = (res.data or [None])[0]
    if not row:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Subject was not returned after creation.",
        )
    return SubjectItem(**row)


def _validate_faculty_subjects(client, current_user: AuthenticatedUser, subject_ids: list[str]) -> list[str]:
    unique_ids = list(dict.fromkeys([sid for sid in subject_ids if sid]))
    if not unique_ids:
        return []
    query = client.table("subjects").select("id").in_("id", unique_ids)
    if current_user.role != "admin":
        query = query.eq("faculty_id", current_user.id)
    res = query.execute()
    found_ids = {r["id"] for r in (res.data or [])}
    if len(found_ids) != len(unique_ids):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="One or more selected subjects do not exist or do not belong to you.",
        )
    return unique_ids


def get_managed_student_detail(
    current_user: AuthenticatedUser,
    student_id: str,
) -> StudentDetailResponse:
    """Return full profile, academic, subject, and accessibility details for a linked student."""
    client = _get_db_client(current_user)
    _assert_faculty_linked(client, current_user, student_id)

    try:
        p_res = (
            client.table("profiles")
            .select("id,role,full_name,email,phone,is_active,must_change_password,created_at")
            .eq("id", student_id)
            .eq("role", "student")
            .maybe_single()
            .execute()
        )
        if not p_res or not p_res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Student account not found.",
            )
        profile = p_res.data

        sp_res = (
            client.table("student_profiles")
            .select("user_id,roll_number,course_id,semester,section,extended_time_multiplier")
            .eq("user_id", student_id)
            .maybe_single()
            .execute()
        )
        sp = sp_res.data if sp_res and sp_res.data else {}

        course_name = None
        course_code = None
        course_id = sp.get("course_id")
        if course_id:
            c_res = (
                client.table("courses")
                .select("name,code")
                .eq("id", course_id)
                .maybe_single()
                .execute()
            )
            if c_res and c_res.data:
                course_name = c_res.data.get("name")
                course_code = c_res.data.get("code")

        ap_res = (
            client.table("student_accessibility_profiles")
            .select("*")
            .eq("student_id", student_id)
            .maybe_single()
            .execute()
        )
        accessibility = ap_res.data if ap_res and ap_res.data else None

        rel_type = None
        if current_user.role == "faculty":
            rel_res = (
                client.table("faculty_student_links")
                .select("relationship_type")
                .eq("faculty_id", current_user.id)
                .eq("student_id", student_id)
                .maybe_single()
                .execute()
            )
            rel_type = rel_res.data.get("relationship_type") if rel_res and rel_res.data else None

        ss_res = (
            client.table("student_subjects")
            .select("subject_id")
            .eq("student_id", student_id)
            .execute()
        )
        enrolled_ids = [r["subject_id"] for r in (ss_res.data or [])]
        subjects: list[SubjectItem] = []
        if enrolled_ids:
            sub_query = (
                client.table("subjects")
                .select("id,course_id,code,name,description")
                .in_("id", enrolled_ids)
                .order("name")
            )
            if current_user.role != "admin":
                sub_query = sub_query.eq("faculty_id", current_user.id)
            sub_res = sub_query.execute()
            subjects = [SubjectItem(**r) for r in (sub_res.data or [])]
    except HTTPException:
        raise
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load student details.",
        ) from exc

    return StudentDetailResponse(
        id=profile["id"],
        full_name=profile["full_name"],
        email=profile["email"],
        phone=profile.get("phone"),
        is_active=profile["is_active"],
        must_change_password=profile["must_change_password"],
        created_at=profile.get("created_at"),
        roll_number=sp.get("roll_number"),
        course_id=course_id,
        course_name=course_name,
        course_code=course_code,
        semester=sp.get("semester"),
        section=sp.get("section"),
        extended_time_multiplier=float(sp.get("extended_time_multiplier") or 1.0),
        relationship_type=rel_type,
        subjects=subjects,
        accessibility=accessibility,
    )


def update_managed_student(
    current_user: AuthenticatedUser,
    student_id: str,
    payload: UpdateManagedStudentRequest,
) -> StudentDetailResponse:
    """Update permitted profile, academic, subject enrollment, and accessibility details."""
    client = _get_db_client(current_user)
    _assert_faculty_linked(client, current_user, student_id)

    try:
        dup_roll = (
            client.table("student_profiles")
            .select("user_id")
            .eq("roll_number", payload.roll_number)
            .neq("user_id", student_id)
            .maybe_single()
            .execute()
        )
        if dup_roll and dup_roll.data:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another student already uses this roll number.",
            )

        if payload.course_id:
            course = (
                client.table("courses")
                .select("id")
                .eq("id", payload.course_id)
                .maybe_single()
                .execute()
            )
            if not course or not course.data:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Selected course not found.",
                )

        # Update profiles permitted fields only.
        client.table("profiles").update(
            {"full_name": payload.full_name, "phone": payload.phone}
        ).eq("id", student_id).eq("role", "student").execute()

        # Update student_profiles.
        client.table("student_profiles").update(
            {
                "roll_number": payload.roll_number,
                "course_id": payload.course_id,
                "semester": payload.semester,
                "section": payload.section,
                "extended_time_multiplier": payload.extended_time_multiplier,
            }
        ).eq("user_id", student_id).execute()

        # Sync subject enrollments strictly for subjects owned by this faculty.
        if payload.subject_ids is not None:
            valid_ids = _validate_faculty_subjects(client, current_user, payload.subject_ids)
            owned_query = client.table("subjects").select("id")
            if current_user.role != "admin":
                owned_query = owned_query.eq("faculty_id", current_user.id)
            owned_res = owned_query.execute()
            owned_ids = [r["id"] for r in (owned_res.data or [])]
            if owned_ids:
                client.table("student_subjects").delete().eq(
                    "student_id", student_id
                ).in_("subject_id", owned_ids).execute()
            if valid_ids:
                client.table("student_subjects").insert(
                    [
                        {"student_id": student_id, "subject_id": sid}
                        for sid in valid_ids
                    ]
                ).execute()

        # Update accessibility preferences if supplied.
        if payload.accessibility is not None:
            client.table("student_accessibility_profiles").upsert(
                _build_accessibility_row(student_id, payload.accessibility),
                on_conflict="student_id",
            ).execute()
    except HTTPException:
        raise
    except PostgrestAPIError as exc:
        if "23505" in str(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Roll number is already assigned to another student.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update student record.",
        ) from exc

    return get_managed_student_detail(current_user, student_id)
