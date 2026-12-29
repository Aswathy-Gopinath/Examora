from datetime import datetime, timezone

from fastapi import HTTPException, status
from postgrest.exceptions import APIError as PostgrestAPIError

from app.core.config import get_settings
from app.core.security import AuthenticatedUser
from app.db.supabase import get_supabase_admin_client, get_supabase_user_client
from app.schemas.dashboard import (
    FacultyDashboardResponse,
    FacultyDashboardStats,
    FacultyExamItem,
    FacultySubmissionItem,
    StudentAcademicSummary,
    StudentDashboardResponse,
    StudentDashboardSummary,
    StudentExamItem,
    StudentPublishedResultItem,
    UpdateAccessibilityPreferencesRequest,
    UpdateFacultyProfileRequest,
    UpdateStudentProfileRequest,
)


def _get_db_client(current_user: AuthenticatedUser):
    """Use backend service role when configured; otherwise caller's RLS-scoped JWT client."""
    settings = get_settings()
    if settings.supabase_admin_configured:
        return get_supabase_admin_client()
    return get_supabase_user_client(current_user.access_token)


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def get_student_dashboard(current_user: AuthenticatedUser) -> StudentDashboardResponse:
    """Build real student dashboard strictly scoped to current_user.id."""
    client = _get_db_client(current_user)
    student_id = current_user.id
    now = datetime.now(timezone.utc)

    try:
        sp_res = (
            client.table("student_profiles")
            .select("user_id,roll_number,course_id,semester,section,extended_time_multiplier")
            .eq("user_id", student_id)
            .maybe_single()
            .execute()
        )
        sp = sp_res.data if sp_res and sp_res.data else {}
        course_id = sp.get("course_id")

        course_name = None
        course_code = None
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

        ss_res = (
            client.table("student_subjects")
            .select("subject_id")
            .eq("student_id", student_id)
            .execute()
        )
        enrolled_subject_ids = [r["subject_id"] for r in (ss_res.data or [])]
        enrolled_subject_names: list[str] = []
        if enrolled_subject_ids:
            sub_res = (
                client.table("subjects")
                .select("id,name")
                .in_("id", enrolled_subject_ids)
                .execute()
            )
            enrolled_subject_names = sorted([r["name"] for r in (sub_res.data or [])])

        # Fetch assignments targeting student directly or student's course.
        direct_res = (
            client.table("exam_assignments")
            .select("exam_id")
            .eq("student_id", student_id)
            .execute()
        )
        assigned_exam_ids = {r["exam_id"] for r in (direct_res.data or [])}

        if course_id:
            course_assign_res = (
                client.table("exam_assignments")
                .select("exam_id")
                .eq("course_id", course_id)
                .execute()
            )
            assigned_exam_ids.update(r["exam_id"] for r in (course_assign_res.data or []))

        exams_map: dict[str, dict] = {}
        subject_name_map: dict[str, str] = {}
        if assigned_exam_ids:
            ex_res = (
                client.table("exams")
                .select(
                    "id,title,subject_id,exam_type,duration_minutes,total_marks,"
                    "status,scheduled_start,scheduled_end"
                )
                .in_("id", list(assigned_exam_ids))
                .eq("status", "published")
                .execute()
            )
            for row in ex_res.data or []:
                exams_map[row["id"]] = row

            exam_subject_ids = list(
                {row["subject_id"] for row in exams_map.values() if row.get("subject_id")}
            )
            if exam_subject_ids:
                es_res = (
                    client.table("subjects")
                    .select("id,name")
                    .in_("id", exam_subject_ids)
                    .execute()
                )
                subject_name_map = {r["id"]: r["name"] for r in (es_res.data or [])}

        # Fetch student's own attempts.
        att_res = (
            client.table("exam_attempts")
            .select("id,exam_id,status,submitted_at")
            .eq("student_id", student_id)
            .execute()
        )
        attempt_by_exam = {r["exam_id"]: r for r in (att_res.data or [])}

        # Include titles for any completed exam even if assignment changed later.
        missing_exam_ids = [
            eid for eid in attempt_by_exam.keys() if eid not in exams_map
        ]
        if missing_exam_ids:
            extra_ex_res = (
                client.table("exams")
                .select(
                    "id,title,subject_id,exam_type,duration_minutes,total_marks,"
                    "status,scheduled_start,scheduled_end"
                )
                .in_("id", missing_exam_ids)
                .execute()
            )
            for row in extra_ex_res.data or []:
                exams_map[row["id"]] = row

        # Fetch student's own PUBLISHED results only.
        res_query = (
            client.table("results")
            .select(
                "attempt_id,exam_id,mcq_score,descriptive_score,total_score,"
                "max_score,overall_feedback,published_at"
            )
            .eq("student_id", student_id)
            .eq("result_status", "published")
            .order("published_at", desc=True)
            .execute()
        )
        published_rows = res_query.data or []
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load student dashboard data from Supabase.",
        ) from exc

    upcoming_exams: list[StudentExamItem] = []
    available_exams: list[StudentExamItem] = []
    completed_exams: list[StudentExamItem] = []

    for exam_id, exam in exams_map.items():
        attempt = attempt_by_exam.get(exam_id)
        item = StudentExamItem(
            id=exam_id,
            title=exam["title"],
            subject_name=subject_name_map.get(exam.get("subject_id", "")),
            exam_type=exam["exam_type"],
            duration_minutes=exam["duration_minutes"],
            total_marks=float(exam.get("total_marks") or 0),
            scheduled_start=exam.get("scheduled_start"),
            scheduled_end=exam.get("scheduled_end"),
            attempt_status=attempt.get("status") if attempt else None,
            submitted_at=attempt.get("submitted_at") if attempt else None,
        )

        if attempt and attempt.get("status") in ("submitted", "timed_out"):
            completed_exams.append(item)
            continue

        if exam.get("status") != "published":
            continue

        start_dt = _parse_iso(exam.get("scheduled_start"))
        end_dt = _parse_iso(exam.get("scheduled_end"))

        if start_dt and start_dt > now:
            upcoming_exams.append(item)
        elif (not end_dt or end_dt >= now) or (attempt and attempt.get("status") == "in_progress"):
            available_exams.append(item)

    upcoming_exams.sort(key=lambda e: e.scheduled_start or "")
    available_exams.sort(key=lambda e: e.scheduled_end or "9999")
    completed_exams.sort(key=lambda e: e.submitted_at or "", reverse=True)

    published_results = [
        StudentPublishedResultItem(
            attempt_id=r["attempt_id"],
            exam_id=r["exam_id"],
            exam_title=exams_map.get(r["exam_id"], {}).get("title", "Examination"),
            mcq_score=float(r.get("mcq_score") or 0),
            descriptive_score=float(r.get("descriptive_score") or 0),
            total_score=float(r.get("total_score") or 0),
            max_score=float(r.get("max_score") or 0),
            overall_feedback=r.get("overall_feedback"),
            published_at=r.get("published_at"),
        )
        for r in published_rows
    ]

    return StudentDashboardResponse(
        academic=StudentAcademicSummary(
            roll_number=sp.get("roll_number"),
            course_name=course_name,
            course_code=course_code,
            semester=sp.get("semester"),
            section=sp.get("section"),
            extended_time_multiplier=float(sp.get("extended_time_multiplier") or 1.0),
            subjects=enrolled_subject_names,
        ),
        summary=StudentDashboardSummary(
            assigned_count=len(upcoming_exams) + len(available_exams) + len(completed_exams),
            upcoming_count=len(upcoming_exams),
            available_count=len(available_exams),
            completed_count=len(completed_exams),
            published_results_count=len(published_results),
        ),
        upcoming_exams=upcoming_exams,
        available_exams=available_exams,
        completed_exams=completed_exams,
        published_results=published_results,
    )


def get_faculty_dashboard(current_user: AuthenticatedUser) -> FacultyDashboardResponse:
    """Build real faculty dashboard strictly scoped to owned exams and linked students."""
    client = _get_db_client(current_user)
    faculty_id = current_user.id
    now = datetime.now(timezone.utc)

    try:
        links_res = (
            client.table("faculty_student_links")
            .select("student_id")
            .eq("faculty_id", faculty_id)
            .execute()
        )
        total_students = len(links_res.data or [])

        exams_res = (
            client.table("exams")
            .select(
                "id,title,subject_id,exam_type,status,duration_minutes,total_marks,"
                "scheduled_start,scheduled_end,latest_accessibility_score"
            )
            .eq("faculty_id", faculty_id)
            .order("created_at", desc=True)
            .execute()
        )
        exams = exams_res.data or []
        exam_map = {e["id"]: e for e in exams}
        exam_ids = list(exam_map.keys())

        subject_ids = list({e["subject_id"] for e in exams if e.get("subject_id")})
        subject_map: dict[str, str] = {}
        if subject_ids:
            sub_res = (
                client.table("subjects")
                .select("id,name")
                .in_("id", subject_ids)
                .execute()
            )
            subject_map = {r["id"]: r["name"] for r in (sub_res.data or [])}

        recent_submissions: list[FacultySubmissionItem] = []
        total_submissions = 0
        if exam_ids:
            att_res = (
                client.table("exam_attempts")
                .select("id,exam_id,student_id,status,submitted_at")
                .in_("exam_id", exam_ids)
                .in_("status", ["submitted", "timed_out"])
                .order("submitted_at", desc=True)
                .execute()
            )
            all_submitted = att_res.data or []
            total_submissions = len(all_submitted)
            top_attempts = all_submitted[:10]

            student_ids = list({a["student_id"] for a in top_attempts})
            attempt_ids = [a["id"] for a in top_attempts]
            prof_map: dict[str, str] = {}
            roll_map: dict[str, str] = {}
            result_status_map: dict[str, str] = {}

            if student_ids:
                p_res = (
                    client.table("profiles")
                    .select("id,full_name")
                    .in_("id", student_ids)
                    .execute()
                )
                prof_map = {r["id"]: r["full_name"] for r in (p_res.data or [])}

                sp_res = (
                    client.table("student_profiles")
                    .select("user_id,roll_number")
                    .in_("user_id", student_ids)
                    .execute()
                )
                roll_map = {r["user_id"]: r["roll_number"] for r in (sp_res.data or [])}

            if attempt_ids:
                r_res = (
                    client.table("results")
                    .select("attempt_id,result_status")
                    .in_("attempt_id", attempt_ids)
                    .execute()
                )
                result_status_map = {r["attempt_id"]: r["result_status"] for r in (r_res.data or [])}

            recent_submissions = [
                FacultySubmissionItem(
                    attempt_id=a["id"],
                    exam_id=a["exam_id"],
                    exam_title=exam_map.get(a["exam_id"], {}).get("title", "Examination"),
                    student_id=a["student_id"],
                    student_name=prof_map.get(a["student_id"], "Student"),
                    roll_number=roll_map.get(a["student_id"]),
                    status=a["status"],
                    submitted_at=a.get("submitted_at"),
                    result_status=result_status_map.get(a["id"]),
                )
                for a in top_attempts
            ]
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load faculty dashboard data from Supabase.",
        ) from exc

    draft_count = 0
    scheduled_count = 0
    published_count = 0
    upcoming_list: list[FacultyExamItem] = []

    for e in exams:
        st = e.get("status")
        start_dt = _parse_iso(e.get("scheduled_start"))
        if st in ("draft", "analyzing", "needs_fixes", "ready_to_publish"):
            draft_count += 1
        if st == "published":
            published_count += 1
        if start_dt and start_dt > now and st != "archived":
            scheduled_count += 1
            upcoming_list.append(
                FacultyExamItem(
                    id=e["id"],
                    title=e["title"],
                    subject_name=subject_map.get(e.get("subject_id", "")),
                    exam_type=e["exam_type"],
                    status=e["status"],
                    duration_minutes=e["duration_minutes"],
                    total_marks=float(e.get("total_marks") or 0),
                    scheduled_start=e.get("scheduled_start"),
                    scheduled_end=e.get("scheduled_end"),
                    latest_accessibility_score=(
                        float(e["latest_accessibility_score"])
                        if e.get("latest_accessibility_score") is not None
                        else None
                    ),
                )
            )
        elif start_dt and st == "published":
            scheduled_count += 1

    upcoming_list.sort(key=lambda e: e.scheduled_start or "")

    return FacultyDashboardResponse(
        stats=FacultyDashboardStats(
            total_students_managed=total_students,
            total_exams_created=len(exams),
            draft_exams=draft_count,
            scheduled_exams=scheduled_count,
            published_exams=published_count,
            upcoming_exams=len(upcoming_list),
            total_submissions=total_submissions,
        ),
        upcoming_exams=upcoming_list[:10],
        recent_submissions=recent_submissions,
    )


def update_student_personal_profile(
    current_user: AuthenticatedUser,
    payload: UpdateStudentProfileRequest,
) -> dict:
    """Update only permitted personal fields on the authenticated student's profile."""
    client = _get_db_client(current_user)
    try:
        res = (
            client.table("profiles")
            .update({"full_name": payload.full_name, "phone": payload.phone})
            .eq("id", current_user.id)
            .execute()
        )
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update student profile.",
        ) from exc

    return {"message": "Profile updated successfully.", "profile": (res.data or [None])[0]}


def update_faculty_profile(
    current_user: AuthenticatedUser,
    payload: UpdateFacultyProfileRequest,
) -> dict:
    """Update permitted personal and academic/department fields for authenticated faculty."""
    client = _get_db_client(current_user)
    try:
        if payload.employee_id:
            dup = (
                client.table("faculty_profiles")
                .select("user_id")
                .eq("employee_id", payload.employee_id)
                .neq("user_id", current_user.id)
                .maybe_single()
                .execute()
            )
            if dup and dup.data:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Another faculty account already uses this employee ID.",
                )

        client.table("profiles").update(
            {"full_name": payload.full_name, "phone": payload.phone}
        ).eq("id", current_user.id).execute()

        faculty_row = {
            "user_id": current_user.id,
            "employee_id": payload.employee_id,
            "department": payload.department,
            "designation": payload.designation,
            "institution": payload.institution,
            "bio": payload.bio,
            "profile_completed": bool(payload.department or payload.institution),
        }
        res = (
            client.table("faculty_profiles")
            .upsert(faculty_row, on_conflict="user_id")
            .execute()
        )
    except HTTPException:
        raise
    except PostgrestAPIError as exc:
        if "23505" in str(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Employee ID is already in use.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update faculty profile.",
        ) from exc

    return {
        "message": "Faculty profile updated successfully.",
        "faculty_profile": (res.data or [None])[0],
    }


def update_student_accessibility_preferences(
    current_user: AuthenticatedUser,
    payload: UpdateAccessibilityPreferencesRequest,
) -> dict:
    """Save student's own accessibility preferences to student_accessibility_profiles."""
    client = _get_db_client(current_user)
    row = {
        "student_id": current_user.id,
        **payload.model_dump(),
    }
    try:
        res = (
            client.table("student_accessibility_profiles")
            .upsert(row, on_conflict="student_id")
            .execute()
        )
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save accessibility preferences.",
        ) from exc

    return {
        "message": "Accessibility preferences saved successfully.",
        "accessibility_profile": (res.data or [row])[0],
    }
