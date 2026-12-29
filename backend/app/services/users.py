import secrets
import string

from fastapi import HTTPException, status
from postgrest.exceptions import APIError as PostgrestAPIError
from supabase_auth.errors import AuthApiError

from app.core.config import get_settings
from app.core.security import AuthenticatedUser
from app.db.supabase import (
    SupabaseConfigError,
    get_supabase_admin_client,
    get_supabase_user_client,
)
from app.schemas.auth import (
    AccessibilityPreferencesInput,
    AdminUserItem,
    CurrentUserResponse,
    FacultyCreateStudentRequest,
    ManagedStudentItem,
    ProvisionedStudentResponse,
    RegisterRequest,
    RegisterResponse,
    ResetPasswordResponse,
)

_TEMP_PASSWORD_ALPHABET = string.ascii_letters + string.digits + "!@#$%"


def generate_temporary_password(length: int = 12) -> str:
    """Generate a cryptographically secure password with letters, digits, and a symbol."""
    required = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice("!@#$%"),
    ]
    remaining = [
        secrets.choice(_TEMP_PASSWORD_ALPHABET)
        for _ in range(max(length, 8) - len(required))
    ]
    chars = required + remaining
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def _require_admin_client():
    try:
        return get_supabase_admin_client()
    except SupabaseConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Backend privileged operations require SUPABASE_SECRET_KEY in backend/.env. "
                "Add your Supabase secret key locally on the backend and restart FastAPI."
            ),
        ) from exc


def _is_duplicate_error(exc: Exception) -> bool:
    text = str(exc).lower()
    return any(
        token in text
        for token in (
            "already registered",
            "already exists",
            "duplicate key",
            "23505",
            "unique constraint",
        )
    )


def _rollback_auth_user(admin_client, user_id: str) -> None:
    """Best-effort cleanup if profile inserts fail after auth user creation."""
    try:
        admin_client.auth.admin.delete_user(user_id)
    except Exception:
        pass


def _build_accessibility_row(student_id: str, prefs: AccessibilityPreferencesInput) -> dict:
    return {
        "student_id": student_id,
        "blindness_type": prefs.blindness_type,
        "accessibility_notes": prefs.accessibility_notes,
        "voice_assistant_enabled": prefs.voice_assistant_enabled,
        "screen_reader_mode": prefs.screen_reader_mode,
        "typing_char_echo": prefs.typing_char_echo,
        "speech_rate": prefs.speech_rate,
        "speech_pitch": prefs.speech_pitch,
        "preferred_voice": prefs.preferred_voice,
        "auto_describe_images": prefs.auto_describe_images,
        "auto_read_math": prefs.auto_read_math,
        "font_scale": prefs.font_scale,
        "line_height": prefs.line_height,
        "letter_spacing": prefs.letter_spacing,
        "contrast_theme": prefs.contrast_theme,
        "dyslexia_friendly_font": prefs.dyslexia_friendly_font,
        "avoid_color_diagrams": prefs.avoid_color_diagrams,
    }


def _create_auth_user(admin_client, email: str, password: str, full_name: str, role: str) -> str:
    try:
        result = admin_client.auth.admin.create_user(
            {
                "email": email,
                "password": password,
                "email_confirm": True,
                "user_metadata": {"full_name": full_name, "role": role},
            }
        )
    except AuthApiError as exc:
        if _is_duplicate_error(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email address already exists.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=getattr(exc, "message", None) or "Unable to create authentication account.",
        ) from exc

    user = getattr(result, "user", None)
    user_id = getattr(user, "id", None) if user else None
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Supabase Auth did not return a user ID.",
        )
    return user_id


def register_user(payload: RegisterRequest) -> RegisterResponse:
    """Create a Faculty or Student account with matching profile records."""
    if payload.role == "student" and not payload.roll_number:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Roll number is required for student registration.",
        )

    admin = _require_admin_client()

    # Pre-check unique constraints before creating auth.users record.
    if payload.role == "student" and payload.roll_number:
        existing_roll = (
            admin.table("student_profiles")
            .select("user_id")
            .eq("roll_number", payload.roll_number)
            .maybe_single()
            .execute()
        )
        if existing_roll and existing_roll.data:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A student account with this roll number already exists.",
            )

    if payload.role == "faculty" and payload.employee_id:
        existing_emp = (
            admin.table("faculty_profiles")
            .select("user_id")
            .eq("employee_id", payload.employee_id)
            .maybe_single()
            .execute()
        )
        if existing_emp and existing_emp.data:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A faculty account with this employee ID already exists.",
            )

    user_id = _create_auth_user(
        admin,
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        role=payload.role,
    )

    try:
        admin.table("profiles").insert(
            {
                "id": user_id,
                "role": payload.role,
                "full_name": payload.full_name,
                "email": payload.email,
                "phone": payload.phone,
                "is_active": True,
                "must_change_password": False,
                "created_by": None,
            }
        ).execute()

        if payload.role == "faculty":
            admin.table("faculty_profiles").insert(
                {
                    "user_id": user_id,
                    "employee_id": payload.employee_id,
                    "department": payload.department,
                    "designation": payload.designation,
                    "institution": payload.institution,
                    "bio": payload.bio,
                    "profile_completed": bool(payload.department or payload.institution),
                }
            ).execute()
        else:
            admin.table("student_profiles").insert(
                {
                    "user_id": user_id,
                    "roll_number": payload.roll_number,
                    "semester": payload.semester,
                    "section": payload.section,
                    "extended_time_multiplier": payload.extended_time_multiplier,
                    "profile_completed": True,
                }
            ).execute()
            admin.table("student_accessibility_profiles").insert(
                _build_accessibility_row(user_id, payload.accessibility)
            ).execute()
    except PostgrestAPIError as exc:
        _rollback_auth_user(admin, user_id)
        if _is_duplicate_error(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email, roll number, or employee ID already exists.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save profile records. Registration was rolled back.",
        ) from exc
    except Exception as exc:
        _rollback_auth_user(admin, user_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected error during registration. Registration was rolled back.",
        ) from exc

    return RegisterResponse(
        user_id=user_id,
        email=payload.email,
        role=payload.role,
        full_name=payload.full_name,
        message="Account created successfully. You can now sign in.",
    )


def get_current_user_details(current_user: AuthenticatedUser) -> CurrentUserResponse:
    """Load role-specific profile data for the authenticated user."""
    settings = get_settings()
    client = (
        get_supabase_admin_client()
        if settings.supabase_admin_configured
        else get_supabase_user_client(current_user.access_token)
    )

    faculty_profile = None
    student_profile = None
    accessibility_profile = None

    try:
        if current_user.role == "faculty":
            res = (
                client.table("faculty_profiles")
                .select("*")
                .eq("user_id", current_user.id)
                .maybe_single()
                .execute()
            )
            faculty_profile = res.data if res else None
        elif current_user.role == "student":
            s_res = (
                client.table("student_profiles")
                .select("*")
                .eq("user_id", current_user.id)
                .maybe_single()
                .execute()
            )
            student_profile = s_res.data if s_res else None
            a_res = (
                client.table("student_accessibility_profiles")
                .select("*")
                .eq("student_id", current_user.id)
                .maybe_single()
                .execute()
            )
            accessibility_profile = a_res.data if a_res else None
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load role profile details.",
        ) from exc

    return CurrentUserResponse(
        profile=current_user.profile,
        faculty_profile=faculty_profile,
        student_profile=student_profile,
        accessibility_profile=accessibility_profile,
    )


def change_own_password(current_user: AuthenticatedUser, new_password: str) -> dict[str, str]:
    """Update the authenticated user's password and clear must_change_password."""
    admin = _require_admin_client()
    try:
        admin.auth.admin.update_user_by_id(
            current_user.id,
            {"password": new_password},
        )
        admin.table("profiles").update(
            {"must_change_password": False}
        ).eq("id", current_user.id).execute()
    except AuthApiError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=getattr(exc, "message", None) or "Unable to update password.",
        ) from exc
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Password updated, but failed to clear password-change flag.",
        ) from exc

    return {"message": "Password updated successfully."}


def provision_student_by_faculty(
    faculty: AuthenticatedUser,
    payload: FacultyCreateStudentRequest,
) -> ProvisionedStudentResponse:
    """Securely create a student account on behalf of faculty with must_change_password=True."""
    admin = _require_admin_client()

    existing_roll = (
        admin.table("student_profiles")
        .select("user_id")
        .eq("roll_number", payload.roll_number)
        .maybe_single()
        .execute()
    )
    if existing_roll and existing_roll.data:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student account with this roll number already exists.",
        )

    if payload.course_id:
        course = (
            admin.table("courses")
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

    valid_subject_ids: list[str] = []
    if payload.subject_ids:
        unique_sids = list(dict.fromkeys([sid for sid in payload.subject_ids if sid]))
        sub_query = admin.table("subjects").select("id").in_("id", unique_sids)
        if faculty.role != "admin":
            sub_query = sub_query.eq("faculty_id", faculty.id)
        sub_res = sub_query.execute()
        found_ids = {r["id"] for r in (sub_res.data or [])}
        if len(found_ids) != len(unique_sids):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="One or more selected subjects do not exist or do not belong to you.",
            )
        valid_subject_ids = unique_sids

    temp_password = payload.temporary_password or generate_temporary_password()
    user_id = _create_auth_user(
        admin,
        email=payload.email,
        password=temp_password,
        full_name=payload.full_name,
        role="student",
    )

    try:
        admin.table("profiles").insert(
            {
                "id": user_id,
                "role": "student",
                "full_name": payload.full_name,
                "email": payload.email,
                "phone": payload.phone,
                "is_active": True,
                "must_change_password": True,
                "created_by": faculty.id,
            }
        ).execute()

        admin.table("student_profiles").insert(
            {
                "user_id": user_id,
                "roll_number": payload.roll_number,
                "course_id": payload.course_id,
                "semester": payload.semester,
                "section": payload.section,
                "extended_time_multiplier": payload.extended_time_multiplier,
                "profile_completed": True,
            }
        ).execute()

        admin.table("student_accessibility_profiles").insert(
            _build_accessibility_row(user_id, payload.accessibility)
        ).execute()

        if faculty.role == "faculty":
            admin.table("faculty_student_links").insert(
                {
                    "faculty_id": faculty.id,
                    "student_id": user_id,
                    "relationship_type": "creator",
                }
            ).execute()

        if valid_subject_ids:
            admin.table("student_subjects").insert(
                [
                    {"student_id": user_id, "subject_id": sid}
                    for sid in valid_subject_ids
                ]
            ).execute()
    except PostgrestAPIError as exc:
        _rollback_auth_user(admin, user_id)
        if _is_duplicate_error(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A student with this email or roll number already exists.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save student profile records. Account creation was rolled back.",
        ) from exc
    except Exception as exc:
        _rollback_auth_user(admin, user_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected error while creating student account. Account creation was rolled back.",
        ) from exc

    setup_instructions = (
        f"Examora Student Account Setup\n"
        f"Name: {payload.full_name}\n"
        f"Roll Number: {payload.roll_number}\n"
        f"Email: {payload.email}\n"
        f"Temporary Password: {temp_password}\n"
        f"Steps: Open Examora Sign In, enter the email and temporary password above, "
        f"and follow the prompt to set your own permanent password on first login."
    )

    return ProvisionedStudentResponse(
        user_id=user_id,
        email=payload.email,
        full_name=payload.full_name,
        roll_number=payload.roll_number,
        must_change_password=True,
        temporary_password=temp_password,
        setup_instructions=setup_instructions,
        message=(
            "Student account created. Share these setup instructions securely; "
            "the student will be required to change the temporary password on first login."
        ),
    )


def _assert_faculty_linked(admin_client, current_user: AuthenticatedUser, student_id: str) -> None:
    if current_user.role == "admin":
        return
    link = (
        admin_client.table("faculty_student_links")
        .select("student_id")
        .eq("faculty_id", current_user.id)
        .eq("student_id", student_id)
        .maybe_single()
        .execute()
    )
    if not link or not link.data:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to manage this student account.",
        )


def list_managed_students(
    current_user: AuthenticatedUser,
    *,
    search: str | None = None,
    course_id: str | None = None,
    semester: str | None = None,
    section: str | None = None,
    is_active: bool | None = None,
) -> list[ManagedStudentItem]:
    """List students authorized for the current faculty member with optional filters."""
    settings = get_settings()
    if settings.supabase_admin_configured:
        client = get_supabase_admin_client()
    else:
        client = get_supabase_user_client(current_user.access_token)

    try:
        if current_user.role == "admin":
            p_res = (
                client.table("profiles")
                .select("id,full_name,email,phone,is_active,must_change_password,created_at")
                .eq("role", "student")
                .order("created_at", desc=True)
                .execute()
            )
            profiles = p_res.data or []
            student_ids = [row["id"] for row in profiles]
        else:
            links_res = (
                client.table("faculty_student_links")
                .select("student_id")
                .eq("faculty_id", current_user.id)
                .execute()
            )
            student_ids = [row["student_id"] for row in (links_res.data or [])]
            if not student_ids:
                return []
            p_res = (
                client.table("profiles")
                .select("id,full_name,email,phone,is_active,must_change_password,created_at")
                .in_("id", student_ids)
                .order("created_at", desc=True)
                .execute()
            )
            profiles = p_res.data or []

        if not student_ids:
            return []

        sp_res = (
            client.table("student_profiles")
            .select("user_id,roll_number,course_id,semester,section,extended_time_multiplier")
            .in_("user_id", student_ids)
            .execute()
        )
        sp_map = {row["user_id"]: row for row in (sp_res.data or [])}

        course_ids = list({r["course_id"] for r in sp_map.values() if r.get("course_id")})
        course_map: dict[str, dict] = {}
        if course_ids:
            c_res = (
                client.table("courses")
                .select("id,name,code")
                .in_("id", course_ids)
                .execute()
            )
            course_map = {r["id"]: r for r in (c_res.data or [])}

        # Subjects owned by this faculty (or all for admin).
        own_sub_query = client.table("subjects").select("id,name")
        if current_user.role != "admin":
            own_sub_query = own_sub_query.eq("faculty_id", current_user.id)
        own_sub_res = own_sub_query.execute()
        sub_name_map = {r["id"]: r["name"] for r in (own_sub_res.data or [])}
        enrolled_map: dict[str, list[str]] = {}
        if sub_name_map:
            ss_res = (
                client.table("student_subjects")
                .select("student_id,subject_id")
                .in_("student_id", student_ids)
                .in_("subject_id", list(sub_name_map.keys()))
                .execute()
            )
            for row in ss_res.data or []:
                enrolled_map.setdefault(row["student_id"], []).append(row["subject_id"])

        ap_res = (
            client.table("student_accessibility_profiles")
            .select(
                "student_id,blindness_type,contrast_theme,voice_assistant_enabled,"
                "screen_reader_mode,typing_char_echo,font_scale,avoid_color_diagrams"
            )
            .in_("student_id", student_ids)
            .execute()
        )
        ap_map = {row["student_id"]: row for row in (ap_res.data or [])}
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load managed students.",
        ) from exc

    needle = (search or "").strip().lower()
    sem_filter = (semester or "").strip().lower()
    sec_filter = (section or "").strip().lower()

    items: list[ManagedStudentItem] = []
    for prof in profiles:
        sid = prof["id"]
        sp = sp_map.get(sid, {})
        ap = ap_map.get(sid, {})
        cid = sp.get("course_id")
        course = course_map.get(cid, {}) if cid else {}

        if is_active is not None and bool(prof["is_active"]) != is_active:
            continue
        if course_id and cid != course_id:
            continue
        if sem_filter and (sp.get("semester") or "").strip().lower() != sem_filter:
            continue
        if sec_filter and (sp.get("section") or "").strip().lower() != sec_filter:
            continue
        if needle:
            haystack = " ".join(
                [
                    prof.get("full_name") or "",
                    prof.get("email") or "",
                    sp.get("roll_number") or "",
                ]
            ).lower()
            if needle not in haystack:
                continue

        s_ids = enrolled_map.get(sid, [])
        items.append(
            ManagedStudentItem(
                id=sid,
                full_name=prof["full_name"],
                email=prof["email"],
                phone=prof.get("phone"),
                is_active=prof["is_active"],
                must_change_password=prof["must_change_password"],
                roll_number=sp.get("roll_number"),
                course_id=cid,
                course_name=course.get("name"),
                course_code=course.get("code"),
                semester=sp.get("semester"),
                section=sp.get("section"),
                extended_time_multiplier=sp.get("extended_time_multiplier"),
                subject_ids=s_ids,
                subject_names=sorted([sub_name_map[x] for x in s_ids if x in sub_name_map]),
                blindness_type=ap.get("blindness_type"),
                contrast_theme=ap.get("contrast_theme"),
                voice_assistant_enabled=ap.get("voice_assistant_enabled"),
                screen_reader_mode=ap.get("screen_reader_mode"),
                typing_char_echo=ap.get("typing_char_echo"),
                font_scale=ap.get("font_scale"),
                avoid_color_diagrams=ap.get("avoid_color_diagrams"),
                created_at=prof.get("created_at"),
            )
        )
    return items


def reset_student_password(
    current_user: AuthenticatedUser,
    student_id: str,
) -> ResetPasswordResponse:
    """Issue a new one-time temporary password and set must_change_password=True."""
    admin = _require_admin_client()
    _assert_faculty_linked(admin, current_user, student_id)

    temp_password = generate_temporary_password()
    try:
        admin.auth.admin.update_user_by_id(student_id, {"password": temp_password})
        admin.table("profiles").update(
            {"must_change_password": True}
        ).eq("id", student_id).execute()
    except AuthApiError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=getattr(exc, "message", None) or "Unable to reset student password.",
        ) from exc
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update student password flag.",
        ) from exc

    return ResetPasswordResponse(
        user_id=student_id,
        must_change_password=True,
        temporary_password=temp_password,
        message=(
            "Temporary password reset. Share it securely; the student will be "
            "prompted to change it on next login."
        ),
    )


def toggle_student_active(
    current_user: AuthenticatedUser,
    student_id: str,
) -> dict[str, object]:
    """Activate or deactivate a linked student account."""
    admin = _require_admin_client()
    _assert_faculty_linked(admin, current_user, student_id)

    res = (
        admin.table("profiles")
        .select("is_active")
        .eq("id", student_id)
        .eq("role", "student")
        .maybe_single()
        .execute()
    )
    if not res or not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student account not found.",
        )

    new_state = not bool(res.data["is_active"])
    admin.table("profiles").update({"is_active": new_state}).eq("id", student_id).execute()
    return {"user_id": student_id, "is_active": new_state}


def list_all_users() -> list[AdminUserItem]:
    """Return non-sensitive directory of all user profiles for admins."""
    admin = _require_admin_client()
    try:
        res = (
            admin.table("profiles")
            .select("id,role,full_name,email,is_active,must_change_password,created_at")
            .order("created_at", desc=True)
            .execute()
        )
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load users.",
        ) from exc

    return [AdminUserItem(**row) for row in (res.data or [])]
