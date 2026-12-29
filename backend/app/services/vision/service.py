from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException, status
from postgrest.exceptions import APIError as PostgrestAPIError

from app.core.config import get_settings
from app.core.security import AuthenticatedUser
from app.schemas.vision import (
    GenerateImageDescriptionResponse,
    ImageReviewItem,
    ReviewImageRequest,
    StudentVerifiedImageItem,
    VisualInterpretationDraft,
)
from app.services.accessibility.color_check import analyze_image_color_safety
from app.services.exams import (
    QUESTION_IMAGE_BUCKET,
    _assert_exam_owner,
    _assert_question_owner,
    _create_signed_url,
    _get_db_client,
)
from app.services.vision.gemini_service import interpret_image_with_gemini

_MIME_BY_EXT = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def _compose_detailed_text(draft: VisualInterpretationDraft) -> str:
    parts = [draft.detailed_description]
    if draft.labels_and_annotations:
        parts.append("Labels: " + "; ".join(draft.labels_and_annotations))
    if draft.numerical_values_and_trends:
        parts.append("Values/trends: " + "; ".join(draft.numerical_values_and_trends))
    if draft.uncertainty_notes:
        parts.append("Uncertainty note: " + draft.uncertainty_notes)
    return "\n\n".join(parts)[:3000]


def _compose_color_notes(draft: VisualInterpretationDraft, cvd_note: str) -> str:
    notes: list[str] = []
    if draft.uses_color_alone:
        notes.append("AI flag: image may rely on color alone.")
    if draft.color_dependent_details:
        notes.append(f"Color details: {draft.color_dependent_details}")
    if draft.color_remediation_suggestion:
        notes.append(f"Suggestion: {draft.color_remediation_suggestion}")
    if cvd_note:
        notes.append(f"CVD heuristic: {cvd_note}")
    notes.append("Heuristic/AI assessment only — faculty must confirm manually.")
    return " ".join(notes)[:1500]


def _to_review_item(client, img: dict, question: dict, q_number: int) -> ImageReviewItem:
    return ImageReviewItem(
        id=img["id"],
        question_id=question["id"],
        question_number=q_number,
        question_stem_preview=(question.get("stem_text") or "")[:160],
        storage_path=img["storage_path"],
        signed_url=_create_signed_url(client, QUESTION_IMAGE_BUCKET, img["storage_path"]),
        alt_text_short=img.get("alt_text_short"),
        description_detailed=img.get("description_detailed"),
        description_source=img.get("description_source") or "manual",
        verification_status=img.get("verification_status") or "missing",
        color_safety_status=img.get("color_safety_status") or "unchecked",
        color_safety_notes=img.get("color_safety_notes"),
        reviewed_by=img.get("reviewed_by"),
        reviewed_at=img.get("reviewed_at"),
        gemini_configured=get_settings().gemini_configured,
    )


def list_exam_images_for_review(
    current_user: AuthenticatedUser,
    exam_id: str,
) -> list[ImageReviewItem]:
    client = _get_db_client(current_user)
    _assert_exam_owner(client, current_user, exam_id)

    questions = (
        client.table("questions")
        .select("id,order_index,stem_text")
        .eq("exam_id", exam_id)
        .order("order_index")
        .execute()
    ).data or []
    if not questions:
        return []

    q_map = {q["id"]: (q, idx + 1) for idx, q in enumerate(questions)}
    images = (
        client.table("question_images")
        .select("*")
        .in_("question_id", list(q_map.keys()))
        .order("order_index")
        .execute()
    ).data or []

    return [
        _to_review_item(client, img, q_map[img["question_id"]][0], q_map[img["question_id"]][1])
        for img in images
        if img["question_id"] in q_map
    ]


def generate_ai_image_description(
    current_user: AuthenticatedUser,
    image_id: str,
    *,
    regenerate: bool = False,
) -> GenerateImageDescriptionResponse:
    """Generate a factual Gemini AI draft description (always stored as ai_draft, never verified)."""
    client = _get_db_client(current_user)
    img_res = (
        client.table("question_images")
        .select("*")
        .eq("id", image_id)
        .maybe_single()
        .execute()
    )
    if not img_res or not img_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Question image not found.",
        )
    img = img_res.data
    question = _assert_question_owner(client, current_user, img["question_id"])

    # Determine 1-based question number inside exam.
    q_order_rows = (
        client.table("questions")
        .select("id")
        .eq("exam_id", question["exam_id"])
        .order("order_index")
        .execute()
    ).data or []
    q_number = next(
        (i + 1 for i, row in enumerate(q_order_rows) if row["id"] == question["id"]),
        question.get("order_index", 0) + 1,
    )

    # Avoid unnecessary repeat API calls if a VLM draft already exists and regenerate=False.
    if (
        not regenerate
        and img.get("description_source") == "vlm"
        and (img.get("description_detailed") or "").strip()
        and img.get("verification_status") in ("ai_draft", "verified")
    ):
        return GenerateImageDescriptionResponse(
            image=_to_review_item(client, img, question, q_number),
            cached=True,
            model_used=None,
            structured_draft=None,
            message="Returned existing saved AI description. Click Regenerate to call Gemini again.",
        )

    try:
        image_bytes = client.storage.from_(QUESTION_IMAGE_BUCKET).download(img["storage_path"])
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Unable to download image from private storage: {exc}",
        ) from exc

    ext = Path(img["storage_path"]).suffix.lower()
    mime_type = _MIME_BY_EXT.get(ext, "image/png")

    draft, model_used = interpret_image_with_gemini(
        image_bytes=image_bytes,
        mime_type=mime_type,
        question_stem=question.get("stem_text"),
    )
    cvd_analysis = analyze_image_color_safety(image_bytes)

    color_status = (
        "possible_issue"
        if (draft.uses_color_alone or cvd_analysis.possible_color_reliance)
        else "safe"
    )
    composed_desc = _compose_detailed_text(draft)
    composed_color_notes = _compose_color_notes(draft, cvd_analysis.note)

    try:
        upd_res = (
            client.table("question_images")
            .update(
                {
                    "alt_text_short": draft.short_alt_text,
                    "description_detailed": composed_desc,
                    "description_source": "vlm",
                    # CRITICAL: Never auto-verify AI-generated descriptions.
                    "verification_status": "ai_draft",
                    "color_safety_status": color_status,
                    "color_safety_notes": composed_color_notes,
                    "reviewed_by": None,
                    "reviewed_at": None,
                }
            )
            .eq("id", image_id)
            .execute()
        )
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="AI description generated but failed to save to database.",
        ) from exc

    updated_row = (upd_res.data or [img])[0]
    return GenerateImageDescriptionResponse(
        image=_to_review_item(client, updated_row, question, q_number),
        cached=False,
        model_used=model_used,
        structured_draft=draft,
        message=(
            f"AI draft generated using {model_used}. "
            "It is marked ai_draft and will NOT be visible to students or publishable until you review and approve it."
        ),
    )


def review_image_description(
    current_user: AuthenticatedUser,
    image_id: str,
    payload: ReviewImageRequest,
) -> ImageReviewItem:
    """Allow faculty to edit, save draft, approve (verify), or reject an image description."""
    client = _get_db_client(current_user)
    img_res = (
        client.table("question_images")
        .select("*")
        .eq("id", image_id)
        .maybe_single()
        .execute()
    )
    if not img_res or not img_res.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question image not found.")
    img = img_res.data
    question = _assert_question_owner(client, current_user, img["question_id"])

    alt = (
        payload.alt_text_short.strip() or None
        if payload.alt_text_short is not None
        else img.get("alt_text_short")
    )
    desc = (
        payload.description_detailed.strip() or None
        if payload.description_detailed is not None
        else img.get("description_detailed")
    )

    if payload.action == "approve":
        if not desc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Provide a detailed factual description before approving.",
            )
        new_status = "verified"
    elif payload.action == "reject":
        new_status = "needs_revision"
    else:
        new_status = "needs_revision" if desc else "missing"

    updates = {
        "alt_text_short": alt,
        "description_detailed": desc,
        "verification_status": new_status,
        "reviewed_by": current_user.id,
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
    }
    if payload.color_safety_status is not None:
        updates["color_safety_status"] = payload.color_safety_status
    if payload.color_safety_notes is not None:
        updates["color_safety_notes"] = payload.color_safety_notes.strip() or None

    upd = client.table("question_images").update(updates).eq("id", image_id).execute()
    updated_row = (upd.data or [img])[0]

    q_order_rows = (
        client.table("questions")
        .select("id")
        .eq("exam_id", question["exam_id"])
        .order("order_index")
        .execute()
    ).data or []
    q_number = next(
        (i + 1 for i, row in enumerate(q_order_rows) if row["id"] == question["id"]),
        question.get("order_index", 0) + 1,
    )
    return _to_review_item(client, updated_row, question, q_number)


def get_student_verified_images(
    current_user: AuthenticatedUser,
    exam_id: str,
) -> list[StudentVerifiedImageItem]:
    """Return ONLY faculty-verified descriptions to authorized students.

    Unapproved ai_draft / needs_revision / missing descriptions are NEVER leaked.
    """
    client = _get_db_client(current_user)
    student_id = current_user.id

    exam_res = (
        client.table("exams")
        .select("id,status")
        .eq("id", exam_id)
        .eq("status", "published")
        .maybe_single()
        .execute()
    )
    if not exam_res or not exam_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published examination not found.",
        )

    sp_res = (
        client.table("student_profiles")
        .select("course_id")
        .eq("user_id", student_id)
        .maybe_single()
        .execute()
    )
    course_id = sp_res.data.get("course_id") if sp_res and sp_res.data else None

    assigns = (
        client.table("exam_assignments")
        .select("course_id,student_id")
        .eq("exam_id", exam_id)
        .execute()
    ).data or []
    authorized = any(
        a.get("student_id") == student_id
        or (course_id and a.get("course_id") == course_id)
        for a in assigns
    )
    if not authorized:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access this examination.",
        )

    q_rows = (
        client.table("questions").select("id").eq("exam_id", exam_id).execute()
    ).data or []
    q_ids = [q["id"] for q in q_rows]
    if not q_ids:
        return []

    img_rows = (
        client.table("question_images")
        .select(
            "id,question_id,storage_path,alt_text_short,description_detailed,"
            "verification_status,color_safety_status"
        )
        .in_("question_id", q_ids)
        .order("order_index")
        .execute()
    ).data or []

    items: list[StudentVerifiedImageItem] = []
    for img in img_rows:
        is_verified = img.get("verification_status") == "verified"
        if is_verified:
            alt = img.get("alt_text_short")
            desc = img.get("description_detailed")
            narration = desc or alt or "Verified image."
        else:
            # STRICT: Never return unapproved AI text to students.
            alt = None
            desc = None
            narration = "Accessible description pending faculty verification."

        items.append(
            StudentVerifiedImageItem(
                id=img["id"],
                question_id=img["question_id"],
                signed_url=_create_signed_url(client, QUESTION_IMAGE_BUCKET, img["storage_path"]),
                is_verified=is_verified,
                alt_text_short=alt,
                description_detailed=desc,
                spoken_narration=narration,
                color_safety_status=img.get("color_safety_status") or "unchecked",
            )
        )
    return items
