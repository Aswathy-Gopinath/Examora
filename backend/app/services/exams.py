import re
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status
from postgrest.exceptions import APIError as PostgrestAPIError

from app.core.config import get_settings
from app.core.security import AuthenticatedUser
from app.db.supabase import get_supabase_admin_client, get_supabase_user_client
from app.schemas.exams import (
    CreateExamRequest,
    EquationInput,
    ExamDetailResponse,
    ExamFileItem,
    ExamListItem,
    QuestionEquationItem,
    QuestionImageItem,
    QuestionInput,
    QuestionItem,
    QuestionOptionItem,
    UpdateExamRequest,
    UpdateImageDescriptionRequest,
)

SOURCE_PAPER_BUCKET = "exam-source-papers"
QUESTION_IMAGE_BUCKET = "exam-question-images"

MAX_SOURCE_PAPER_BYTES = 50 * 1024 * 1024  # 50 MB
MAX_QUESTION_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB

ALLOWED_PAPER_EXTENSIONS = {
    ".pdf": ("pdf", "application/pdf"),
    ".doc": ("doc", "application/msword"),
    ".docx": (
        "docx",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ),
}
ALLOWED_PAPER_MIMES = {v[1] for v in ALLOWED_PAPER_EXTENSIONS.values()} | {
    "application/octet-stream",
}

ALLOWED_IMAGE_EXTENSIONS = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}
ALLOWED_IMAGE_MIMES = set(ALLOWED_IMAGE_EXTENSIONS.values()) | {
    "application/octet-stream",
}

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_SIGNED_URL_TTL_SECONDS = 300


def _get_db_client(current_user: AuthenticatedUser):
    settings = get_settings()
    if settings.supabase_admin_configured:
        return get_supabase_admin_client()
    return get_supabase_user_client(current_user.access_token)


def _safe_filename(filename: str | None, default_ext: str) -> str:
    raw = Path(filename or f"file{default_ext}").name
    cleaned = _SAFE_NAME_RE.sub("_", raw).strip("._")
    if not cleaned:
        cleaned = f"file{default_ext}"
    return f"{uuid4().hex[:12]}_{cleaned}"


def _create_signed_url(client, bucket: str, path: str) -> str | None:
    try:
        res = client.storage.from_(bucket).create_signed_url(path, _SIGNED_URL_TTL_SECONDS)
        if isinstance(res, dict):
            return res.get("signedURL") or res.get("signedUrl")
    except Exception:
        return None
    return None


def _assert_exam_owner(client, current_user: AuthenticatedUser, exam_id: str) -> dict:
    res = (
        client.table("exams")
        .select("*")
        .eq("id", exam_id)
        .maybe_single()
        .execute()
    )
    if not res or not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Examination not found.",
        )
    exam = res.data
    if current_user.role != "admin" and exam.get("faculty_id") != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to manage this examination.",
        )
    return exam


def _assert_subject_owner(client, current_user: AuthenticatedUser, subject_id: str) -> None:
    res = (
        client.table("subjects")
        .select("id,faculty_id")
        .eq("id", subject_id)
        .maybe_single()
        .execute()
    )
    if not res or not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected subject not found.",
        )
    if current_user.role != "admin" and res.data.get("faculty_id") != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to create exams for this subject.",
        )


def _sync_exam_assignments(
    client,
    exam_id: str,
    course_ids: list[str] | None,
    student_ids: list[str] | None,
) -> None:
    if course_ids is not None:
        client.table("exam_assignments").delete().eq("exam_id", exam_id).not_.is_(
            "course_id", "null"
        ).execute()
        unique_courses = list(dict.fromkeys([c for c in course_ids if c]))
        if unique_courses:
            client.table("exam_assignments").insert(
                [{"exam_id": exam_id, "course_id": cid} for cid in unique_courses]
            ).execute()

    if student_ids is not None:
        client.table("exam_assignments").delete().eq("exam_id", exam_id).not_.is_(
            "student_id", "null"
        ).execute()
        unique_students = list(dict.fromkeys([s for s in student_ids if s]))
        if unique_students:
            client.table("exam_assignments").insert(
                [{"exam_id": exam_id, "student_id": sid} for sid in unique_students]
            ).execute()


def list_faculty_exams(current_user: AuthenticatedUser) -> list[ExamListItem]:
    client = _get_db_client(current_user)
    try:
        query = client.table("exams").select("*").order("created_at", desc=True)
        if current_user.role != "admin":
            query = query.eq("faculty_id", current_user.id)
        exams = (query.execute()).data or []
        if not exams:
            return []

        exam_ids = [e["id"] for e in exams]
        subject_ids = list({e["subject_id"] for e in exams if e.get("subject_id")})
        sub_map: dict[str, str] = {}
        if subject_ids:
            sub_res = client.table("subjects").select("id,name").in_("id", subject_ids).execute()
            sub_map = {r["id"]: r["name"] for r in (sub_res.data or [])}

        q_res = client.table("questions").select("exam_id").in_("exam_id", exam_ids).execute()
        q_counts: dict[str, int] = {}
        for row in q_res.data or []:
            q_counts[row["exam_id"]] = q_counts.get(row["exam_id"], 0) + 1

        f_res = client.table("exam_files").select("exam_id").in_("exam_id", exam_ids).execute()
        f_counts: dict[str, int] = {}
        for row in f_res.data or []:
            f_counts[row["exam_id"]] = f_counts.get(row["exam_id"], 0) + 1
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load examinations.",
        ) from exc

    return [
        ExamListItem(
            id=e["id"],
            title=e["title"],
            subject_id=e["subject_id"],
            subject_name=sub_map.get(e["subject_id"]),
            exam_type=e["exam_type"],
            creation_source=e["creation_source"],
            status=e["status"],
            duration_minutes=e["duration_minutes"],
            total_marks=float(e.get("total_marks") or 0),
            publish_threshold=float(e.get("publish_threshold") or 97.0),
            latest_accessibility_score=(
                float(e["latest_accessibility_score"])
                if e.get("latest_accessibility_score") is not None
                else None
            ),
            critical_issue_count=int(e.get("critical_issue_count") or 0),
            results_release_mode=e["results_release_mode"],
            scheduled_start=e.get("scheduled_start"),
            scheduled_end=e.get("scheduled_end"),
            question_count=q_counts.get(e["id"], 0),
            file_count=f_counts.get(e["id"], 0),
            created_at=e.get("created_at"),
            updated_at=e.get("updated_at"),
        )
        for e in exams
    ]


def create_exam(current_user: AuthenticatedUser, payload: CreateExamRequest) -> ExamDetailResponse:
    client = _get_db_client(current_user)
    _assert_subject_owner(client, current_user, payload.subject_id)

    try:
        res = (
            client.table("exams")
            .insert(
                {
                    "faculty_id": current_user.id,
                    "subject_id": payload.subject_id,
                    "title": payload.title,
                    "description": payload.description,
                    "instructions": payload.instructions,
                    "exam_type": payload.exam_type,
                    "creation_source": payload.creation_source,
                    "duration_minutes": payload.duration_minutes,
                    "total_marks": payload.total_marks,
                    "publish_threshold": payload.publish_threshold,
                    "results_release_mode": payload.results_release_mode,
                    "scheduled_start": (
                        payload.scheduled_start.isoformat() if payload.scheduled_start else None
                    ),
                    "scheduled_end": (
                        payload.scheduled_end.isoformat() if payload.scheduled_end else None
                    ),
                    "status": "draft",
                }
            )
            .execute()
        )
        exam_row = (res.data or [None])[0]
        if not exam_row:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Examination was not returned after creation.",
            )
        _sync_exam_assignments(client, exam_row["id"], payload.course_ids, payload.student_ids)
    except HTTPException:
        raise
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create examination.",
        ) from exc

    return get_exam_detail(current_user, exam_row["id"])


def get_exam_detail(
    current_user: AuthenticatedUser,
    exam_id: str,
) -> ExamDetailResponse:
    client = _get_db_client(current_user)
    exam = _assert_exam_owner(client, current_user, exam_id)

    try:
        sub_res = (
            client.table("subjects")
            .select("name")
            .eq("id", exam["subject_id"])
            .maybe_single()
            .execute()
        )
        subject_name = sub_res.data.get("name") if sub_res and sub_res.data else None

        assign_res = (
            client.table("exam_assignments")
            .select("course_id,student_id")
            .eq("exam_id", exam_id)
            .execute()
        )
        course_ids = [r["course_id"] for r in (assign_res.data or []) if r.get("course_id")]
        student_ids = [r["student_id"] for r in (assign_res.data or []) if r.get("student_id")]

        file_rows = (
            client.table("exam_files")
            .select("*")
            .eq("exam_id", exam_id)
            .order("created_at", desc=True)
            .execute()
        ).data or []
        files = [
            ExamFileItem(
                id=f["id"],
                exam_id=f["exam_id"],
                original_filename=f["original_filename"],
                file_type=f["file_type"],
                mime_type=f.get("mime_type"),
                file_size_bytes=f.get("file_size_bytes"),
                storage_path=f["storage_path"],
                processing_status=f["processing_status"],
                signed_url=_create_signed_url(client, SOURCE_PAPER_BUCKET, f["storage_path"]),
                created_at=f.get("created_at"),
            )
            for f in file_rows
        ]

        q_rows = (
            client.table("questions")
            .select("*")
            .eq("exam_id", exam_id)
            .order("order_index")
            .execute()
        ).data or []
        q_ids = [q["id"] for q in q_rows]

        options_by_q: dict[str, list[dict]] = {}
        keys_by_q: dict[str, dict] = {}
        images_by_q: dict[str, list[dict]] = {}
        equations_by_q: dict[str, list[dict]] = {}

        if q_ids:
            for r in (
                client.table("question_options")
                .select("*")
                .in_("question_id", q_ids)
                .order("order_index")
                .execute()
            ).data or []:
                options_by_q.setdefault(r["question_id"], []).append(r)

            for r in (
                client.table("question_answer_keys")
                .select("*")
                .in_("question_id", q_ids)
                .execute()
            ).data or []:
                keys_by_q[r["question_id"]] = r

            for r in (
                client.table("question_images")
                .select("*")
                .in_("question_id", q_ids)
                .order("order_index")
                .execute()
            ).data or []:
                images_by_q.setdefault(r["question_id"], []).append(r)

            for r in (
                client.table("question_equations")
                .select("*")
                .in_("question_id", q_ids)
                .order("order_index")
                .execute()
            ).data or []:
                equations_by_q.setdefault(r["question_id"], []).append(r)
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load examination details.",
        ) from exc

    questions: list[QuestionItem] = []
    computed_sum = 0.0
    for q in q_rows:
        qid = q["id"]
        marks = float(q.get("marks") or 0)
        computed_sum += marks
        key = keys_by_q.get(qid, {})
        correct_opt_id = key.get("correct_option_id")

        questions.append(
            QuestionItem(
                id=qid,
                exam_id=exam_id,
                order_index=q["order_index"],
                question_type=q["question_type"],
                stem_text=q["stem_text"],
                stem_source=q["stem_source"],
                marks=marks,
                explanation=key.get("explanation"),
                grading_rubric=key.get("grading_rubric"),
                options=[
                    QuestionOptionItem(
                        id=o["id"],
                        label=o["label"],
                        option_text=o["option_text"],
                        latex_source=o.get("latex_source"),
                        order_index=o["order_index"],
                        is_correct=(o["id"] == correct_opt_id),
                    )
                    for o in options_by_q.get(qid, [])
                ],
                images=[
                    QuestionImageItem(
                        id=img["id"],
                        storage_path=img["storage_path"],
                        alt_text_short=img.get("alt_text_short"),
                        description_detailed=img.get("description_detailed"),
                        description_source=img["description_source"],
                        verification_status=img["verification_status"],
                        color_safety_status=img["color_safety_status"],
                        order_index=img["order_index"],
                        signed_url=_create_signed_url(
                            client, QUESTION_IMAGE_BUCKET, img["storage_path"]
                        ),
                    )
                    for img in images_by_q.get(qid, [])
                ],
                equations=[
                    QuestionEquationItem(
                        id=eq["id"],
                        position_token=eq["position_token"],
                        latex_source=eq["latex_source"],
                        mathml=eq.get("mathml"),
                        speech_text=eq.get("speech_text"),
                        speech_override=bool(eq.get("speech_override")),
                        verification_status=eq["verification_status"],
                        order_index=eq["order_index"],
                    )
                    for eq in equations_by_q.get(qid, [])
                ],
            )
        )

    return ExamDetailResponse(
        id=exam["id"],
        title=exam["title"],
        subject_id=exam["subject_id"],
        subject_name=subject_name,
        description=exam.get("description"),
        instructions=exam.get("instructions"),
        exam_type=exam["exam_type"],
        creation_source=exam["creation_source"],
        status=exam["status"],
        duration_minutes=exam["duration_minutes"],
        total_marks=float(exam.get("total_marks") or 0),
        computed_marks_sum=round(computed_sum, 2),
        publish_threshold=float(exam.get("publish_threshold") or 97.0),
        latest_accessibility_score=(
            float(exam["latest_accessibility_score"])
            if exam.get("latest_accessibility_score") is not None
            else None
        ),
        critical_issue_count=int(exam.get("critical_issue_count") or 0),
        results_release_mode=exam["results_release_mode"],
        scheduled_start=exam.get("scheduled_start"),
        scheduled_end=exam.get("scheduled_end"),
        published_at=exam.get("published_at"),
        course_ids=course_ids,
        student_ids=student_ids,
        files=files,
        questions=questions,
        created_at=exam.get("created_at"),
        updated_at=exam.get("updated_at"),
    )


def update_exam(
    current_user: AuthenticatedUser,
    exam_id: str,
    payload: UpdateExamRequest,
) -> ExamDetailResponse:
    client = _get_db_client(current_user)
    existing = _assert_exam_owner(client, current_user, exam_id)

    if payload.subject_id is not None:
        _assert_subject_owner(client, current_user, payload.subject_id)

    effective_start = (
        payload.scheduled_start.isoformat()
        if payload.scheduled_start is not None
        else existing.get("scheduled_start")
    )
    effective_end = (
        payload.scheduled_end.isoformat()
        if payload.scheduled_end is not None
        else existing.get("scheduled_end")
    )
    if effective_start and effective_end and effective_end <= effective_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Scheduled end time must be after scheduled start time.",
        )

    updates: dict = {}
    for field in (
        "title",
        "subject_id",
        "description",
        "instructions",
        "exam_type",
        "creation_source",
        "duration_minutes",
        "total_marks",
        "publish_threshold",
        "results_release_mode",
    ):
        val = getattr(payload, field)
        if val is not None:
            updates[field] = val

    if "scheduled_start" in payload.model_fields_set:
        updates["scheduled_start"] = (
            payload.scheduled_start.isoformat() if payload.scheduled_start else None
        )
    if "scheduled_end" in payload.model_fields_set:
        updates["scheduled_end"] = (
            payload.scheduled_end.isoformat() if payload.scheduled_end else None
        )

    try:
        if updates:
            client.table("exams").update(updates).eq("id", exam_id).execute()
        _sync_exam_assignments(client, exam_id, payload.course_ids, payload.student_ids)
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update examination.",
        ) from exc

    return get_exam_detail(current_user, exam_id)


def archive_exam(current_user: AuthenticatedUser, exam_id: str) -> ExamDetailResponse:
    client = _get_db_client(current_user)
    _assert_exam_owner(client, current_user, exam_id)
    try:
        client.table("exams").update({"status": "archived"}).eq("id", exam_id).execute()
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to archive examination.",
        ) from exc
    return get_exam_detail(current_user, exam_id)


def restore_exam_to_draft(current_user: AuthenticatedUser, exam_id: str) -> ExamDetailResponse:
    client = _get_db_client(current_user)
    exam = _assert_exam_owner(client, current_user, exam_id)
    if exam.get("status") == "published":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Published examinations cannot be reverted to draft. Archive instead.",
        )
    try:
        client.table("exams").update({"status": "draft"}).eq("id", exam_id).execute()
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to save examination as draft.",
        ) from exc
    return get_exam_detail(current_user, exam_id)


def delete_draft_exam(current_user: AuthenticatedUser, exam_id: str) -> dict[str, str]:
    client = _get_db_client(current_user)
    exam = _assert_exam_owner(client, current_user, exam_id)
    if exam.get("status") != "draft":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only draft examinations can be deleted. Archive non-draft examinations instead.",
        )
    try:
        client.table("exams").delete().eq("id", exam_id).execute()
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete examination.",
        ) from exc
    return {"message": "Draft examination deleted."}


async def upload_source_paper(
    current_user: AuthenticatedUser,
    exam_id: str,
    file: UploadFile,
) -> ExamFileItem:
    client = _get_db_client(current_user)
    _assert_exam_owner(client, current_user, exam_id)

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_PAPER_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF, DOC, and DOCX files are allowed.",
        )
    file_type, expected_mime = ALLOWED_PAPER_EXTENSIONS[ext]
    if file.content_type and file.content_type not in ALLOWED_PAPER_MIMES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file MIME type.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content) > MAX_SOURCE_PAPER_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds the 50 MB size limit.",
        )

    safe_name = _safe_filename(file.filename, ext)
    storage_path = f"{exam_id}/{safe_name}"
    mime_type = file.content_type or expected_mime

    try:
        client.storage.from_(SOURCE_PAPER_BUCKET).upload(
            path=storage_path,
            file=content,
            file_options={"content-type": mime_type, "upsert": "false"},
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to upload question paper to Supabase Storage.",
        ) from exc

    try:
        res = (
            client.table("exam_files")
            .insert(
                {
                    "exam_id": exam_id,
                    "uploaded_by": current_user.id,
                    "original_filename": Path(file.filename or safe_name).name,
                    "file_type": file_type,
                    "mime_type": mime_type,
                    "file_size_bytes": len(content),
                    "storage_path": storage_path,
                    "processing_status": "uploaded",
                }
            )
            .execute()
        )
        client.table("exams").update({"creation_source": "file_upload"}).eq("id", exam_id).execute()
    except PostgrestAPIError as exc:
        try:
            client.storage.from_(SOURCE_PAPER_BUCKET).remove([storage_path])
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="File uploaded but failed to record metadata in exam_files.",
        ) from exc

    row = (res.data or [None])[0]
    if not row:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Uploaded file metadata was not returned.",
        )
    return ExamFileItem(
        id=row["id"],
        exam_id=row["exam_id"],
        original_filename=row["original_filename"],
        file_type=row["file_type"],
        mime_type=row.get("mime_type"),
        file_size_bytes=row.get("file_size_bytes"),
        storage_path=row["storage_path"],
        processing_status=row["processing_status"],
        signed_url=_create_signed_url(client, SOURCE_PAPER_BUCKET, row["storage_path"]),
        created_at=row.get("created_at"),
    )


def delete_source_paper(
    current_user: AuthenticatedUser,
    exam_id: str,
    file_id: str,
) -> dict[str, str]:
    client = _get_db_client(current_user)
    _assert_exam_owner(client, current_user, exam_id)

    res = (
        client.table("exam_files")
        .select("id,storage_path")
        .eq("id", file_id)
        .eq("exam_id", exam_id)
        .maybe_single()
        .execute()
    )
    if not res or not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source paper file not found.",
        )
    storage_path = res.data["storage_path"]
    try:
        client.storage.from_(SOURCE_PAPER_BUCKET).remove([storage_path])
    except Exception:
        pass
    client.table("exam_files").delete().eq("id", file_id).eq("exam_id", exam_id).execute()
    return {"message": "Source paper deleted."}


def _assert_question_owner(client, current_user: AuthenticatedUser, question_id: str) -> dict:
    q_res = (
        client.table("questions")
        .select("*")
        .eq("id", question_id)
        .maybe_single()
        .execute()
    )
    if not q_res or not q_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question not found.",
        )
    question = q_res.data
    _assert_exam_owner(client, current_user, question["exam_id"])
    return question


def _save_question_options_and_key(
    client,
    question_id: str,
    payload: QuestionInput,
) -> None:
    # Clear existing answer key pointer before replacing options to satisfy composite FK.
    client.table("question_answer_keys").delete().eq("question_id", question_id).execute()
    client.table("question_options").delete().eq("question_id", question_id).execute()

    correct_option_id = None
    if payload.question_type == "mcq" and payload.options:
        opt_rows = [
            {
                "question_id": question_id,
                "label": opt.label,
                "option_text": opt.option_text,
                "latex_source": opt.latex_source,
                "order_index": idx,
            }
            for idx, opt in enumerate(payload.options)
        ]
        inserted = (client.table("question_options").insert(opt_rows).execute()).data or []
        label_to_id = {row["label"]: row["id"] for row in inserted}
        for opt in payload.options:
            if opt.is_correct:
                correct_option_id = label_to_id.get(opt.label)

    client.table("question_answer_keys").upsert(
        {
            "question_id": question_id,
            "correct_option_id": correct_option_id,
            "explanation": payload.explanation,
            "grading_rubric": payload.grading_rubric,
        },
        on_conflict="question_id",
    ).execute()


def create_question(
    current_user: AuthenticatedUser,
    exam_id: str,
    payload: QuestionInput,
) -> ExamDetailResponse:
    client = _get_db_client(current_user)
    _assert_exam_owner(client, current_user, exam_id)

    existing_qs = (
        client.table("questions")
        .select("order_index")
        .eq("exam_id", exam_id)
        .order("order_index", desc=True)
        .limit(1)
        .execute()
    ).data or []
    next_index = (existing_qs[0]["order_index"] + 1) if existing_qs else 0

    try:
        res = (
            client.table("questions")
            .insert(
                {
                    "exam_id": exam_id,
                    "order_index": next_index,
                    "question_type": payload.question_type,
                    "stem_text": payload.stem_text,
                    "stem_source": "manual",
                    "marks": payload.marks,
                }
            )
            .execute()
        )
        q_row = (res.data or [None])[0]
        if not q_row:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Question was not returned after creation.",
            )
        _save_question_options_and_key(client, q_row["id"], payload)
    except HTTPException:
        raise
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create question.",
        ) from exc

    return get_exam_detail(current_user, exam_id)


def update_question(
    current_user: AuthenticatedUser,
    question_id: str,
    payload: QuestionInput,
) -> ExamDetailResponse:
    client = _get_db_client(current_user)
    q = _assert_question_owner(client, current_user, question_id)
    try:
        client.table("questions").update(
            {
                "question_type": payload.question_type,
                "stem_text": payload.stem_text,
                "marks": payload.marks,
            }
        ).eq("id", question_id).execute()
        _save_question_options_and_key(client, question_id, payload)
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update question.",
        ) from exc
    return get_exam_detail(current_user, q["exam_id"])


def delete_question(
    current_user: AuthenticatedUser,
    question_id: str,
) -> ExamDetailResponse:
    client = _get_db_client(current_user)
    q = _assert_question_owner(client, current_user, question_id)
    exam_id = q["exam_id"]
    try:
        client.table("questions").delete().eq("id", question_id).execute()
        # Re-compact order_index values.
        remaining = (
            client.table("questions")
            .select("id")
            .eq("exam_id", exam_id)
            .order("order_index")
            .execute()
        ).data or []
        for idx, row in enumerate(remaining):
            client.table("questions").update({"order_index": idx + 10000}).eq("id", row["id"]).execute()
        for idx, row in enumerate(remaining):
            client.table("questions").update({"order_index": idx}).eq("id", row["id"]).execute()
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to delete question.",
        ) from exc
    return get_exam_detail(current_user, exam_id)


def reorder_questions(
    current_user: AuthenticatedUser,
    exam_id: str,
    question_ids: list[str],
) -> ExamDetailResponse:
    client = _get_db_client(current_user)
    _assert_exam_owner(client, current_user, exam_id)

    rows = (
        client.table("questions").select("id").eq("exam_id", exam_id).execute()
    ).data or []
    existing_ids = {r["id"] for r in rows}
    if set(question_ids) != existing_ids or len(question_ids) != len(existing_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reorder list must contain every question ID in this examination exactly once.",
        )

    try:
        # Two-pass offset avoids UNIQUE (exam_id, order_index) collisions.
        for idx, qid in enumerate(question_ids):
            client.table("questions").update({"order_index": idx + 10000}).eq("id", qid).execute()
        for idx, qid in enumerate(question_ids):
            client.table("questions").update({"order_index": idx}).eq("id", qid).execute()
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to reorder questions.",
        ) from exc

    return get_exam_detail(current_user, exam_id)


async def upload_question_image(
    current_user: AuthenticatedUser,
    question_id: str,
    file: UploadFile,
    alt_text_short: str | None = None,
    description_detailed: str | None = None,
) -> QuestionImageItem:
    client = _get_db_client(current_user)
    q = _assert_question_owner(client, current_user, question_id)
    exam_id = q["exam_id"]

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PNG, JPEG, and WEBP images are allowed (SVG disabled for security).",
        )
    if file.content_type and file.content_type not in ALLOWED_IMAGE_MIMES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image MIME type.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded image is empty.")
    if len(content) > MAX_QUESTION_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image exceeds the 10 MB size limit.",
        )

    safe_name = _safe_filename(file.filename, ext)
    storage_path = f"{exam_id}/{question_id}/{safe_name}"
    mime_type = file.content_type or ALLOWED_IMAGE_EXTENSIONS[ext]

    try:
        client.storage.from_(QUESTION_IMAGE_BUCKET).upload(
            path=storage_path,
            file=content,
            file_options={"content-type": mime_type, "upsert": "false"},
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to upload image to Supabase Storage.",
        ) from exc

    existing = (
        client.table("question_images")
        .select("order_index")
        .eq("question_id", question_id)
        .order("order_index", desc=True)
        .limit(1)
        .execute()
    ).data or []
    next_index = (existing[0]["order_index"] + 1) if existing else 0
    has_desc = bool((description_detailed or "").strip())

    try:
        res = (
            client.table("question_images")
            .insert(
                {
                    "question_id": question_id,
                    "storage_path": storage_path,
                    "alt_text_short": (alt_text_short or "").strip() or None,
                    "description_detailed": (description_detailed or "").strip() or None,
                    "description_source": "manual",
                    "verification_status": "needs_revision" if has_desc else "missing",
                    "color_safety_status": "unchecked",
                    "order_index": next_index,
                }
            )
            .execute()
        )
    except PostgrestAPIError as exc:
        try:
            client.storage.from_(QUESTION_IMAGE_BUCKET).remove([storage_path])
        except Exception:
            pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Image uploaded but failed to save metadata.",
        ) from exc

    row = (res.data or [None])[0]
    return QuestionImageItem(
        id=row["id"],
        storage_path=row["storage_path"],
        alt_text_short=row.get("alt_text_short"),
        description_detailed=row.get("description_detailed"),
        description_source=row["description_source"],
        verification_status=row["verification_status"],
        color_safety_status=row["color_safety_status"],
        order_index=row["order_index"],
        signed_url=_create_signed_url(client, QUESTION_IMAGE_BUCKET, row["storage_path"]),
    )


def update_question_image_description(
    current_user: AuthenticatedUser,
    image_id: str,
    payload: UpdateImageDescriptionRequest,
) -> dict[str, str]:
    client = _get_db_client(current_user)
    img_res = (
        client.table("question_images")
        .select("id,question_id")
        .eq("id", image_id)
        .maybe_single()
        .execute()
    )
    if not img_res or not img_res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question image not found.")
    _assert_question_owner(client, current_user, img_res.data["question_id"])

    desc = (payload.description_detailed or "").strip() or None
    if payload.verified and not desc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide a detailed description before marking an image verified.",
        )

    client.table("question_images").update(
        {
            "alt_text_short": (payload.alt_text_short or "").strip() or None,
            "description_detailed": desc,
            "description_source": "manual",
            "verification_status": "verified" if payload.verified else ("needs_revision" if desc else "missing"),
            "reviewed_by": current_user.id if payload.verified else None,
        }
    ).eq("id", image_id).execute()
    return {"message": "Image description updated."}


def delete_question_image(
    current_user: AuthenticatedUser,
    image_id: str,
) -> dict[str, str]:
    client = _get_db_client(current_user)
    img_res = (
        client.table("question_images")
        .select("id,question_id,storage_path")
        .eq("id", image_id)
        .maybe_single()
        .execute()
    )
    if not img_res or not img_res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question image not found.")
    _assert_question_owner(client, current_user, img_res.data["question_id"])
    try:
        client.storage.from_(QUESTION_IMAGE_BUCKET).remove([img_res.data["storage_path"]])
    except Exception:
        pass
    client.table("question_images").delete().eq("id", image_id).execute()
    return {"message": "Question image deleted."}


def create_question_equation(
    current_user: AuthenticatedUser,
    question_id: str,
    payload: EquationInput,
) -> QuestionEquationItem:
    client = _get_db_client(current_user)
    _assert_question_owner(client, current_user, question_id)

    existing = (
        client.table("question_equations")
        .select("order_index")
        .eq("question_id", question_id)
        .order("order_index", desc=True)
        .limit(1)
        .execute()
    ).data or []
    next_index = (existing[0]["order_index"] + 1) if existing else 0
    token = (payload.position_token or "").strip() or f"[[EQ_{next_index + 1}]]"
    speech = (payload.speech_text or "").strip() or None

    try:
        res = (
            client.table("question_equations")
            .insert(
                {
                    "question_id": question_id,
                    "position_token": token,
                    "latex_source": payload.latex_source,
                    "speech_text": speech,
                    "speech_override": bool(speech) and payload.speech_override,
                    "source_type": "manual",
                    "verification_status": "verified" if (payload.verified and speech) else "missing",
                    "reviewed_by": current_user.id if (payload.verified and speech) else None,
                    "order_index": next_index,
                }
            )
            .execute()
        )
    except PostgrestAPIError as exc:
        if "23505" in str(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Equation token '{token}' already exists on this question.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to add LaTeX equation.",
        ) from exc

    row = (res.data or [None])[0]
    return QuestionEquationItem(
        id=row["id"],
        position_token=row["position_token"],
        latex_source=row["latex_source"],
        mathml=row.get("mathml"),
        speech_text=row.get("speech_text"),
        speech_override=bool(row.get("speech_override")),
        verification_status=row["verification_status"],
        order_index=row["order_index"],
    )


def delete_question_equation(
    current_user: AuthenticatedUser,
    equation_id: str,
) -> dict[str, str]:
    client = _get_db_client(current_user)
    eq_res = (
        client.table("question_equations")
        .select("id,question_id")
        .eq("id", equation_id)
        .maybe_single()
        .execute()
    )
    if not eq_res or not eq_res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Equation not found.")
    _assert_question_owner(client, current_user, eq_res.data["question_id"])
    client.table("question_equations").delete().eq("id", equation_id).execute()
    return {"message": "Equation deleted."}
