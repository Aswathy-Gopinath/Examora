from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException, status
from postgrest.exceptions import APIError as PostgrestAPIError

from app.core.security import AuthenticatedUser
from app.schemas.ingestion import (
    CommitExtractionRequest,
    CommitExtractionResponse,
    ExtractedEquationDraft,
    ExtractedImageDraft,
    ExtractionPreviewResponse,
)
from app.services.exams import (
    QUESTION_IMAGE_BUCKET,
    SOURCE_PAPER_BUCKET,
    _assert_exam_owner,
    _create_signed_url,
    _get_db_client,
)
from app.services.ingestion.docx_extractor import (
    convert_doc_to_docx,
    extract_docx,
    is_libreoffice_available,
)
from app.services.ingestion.ocr import is_tesseract_available
from app.services.ingestion.parser import parse_blocks_into_questions
from app.services.ingestion.pdf_extractor import extract_pdf


def _normalize_stem(text: str) -> str:
    return " ".join(text.lower().split())


def extract_exam_source_file(
    current_user: AuthenticatedUser,
    exam_id: str,
    file_id: str,
) -> ExtractionPreviewResponse:
    """Download an uploaded source paper from private Storage and extract structured drafts.

    Never overwrites the original uploaded file and never marks OCR/math output as verified.
    """
    client = _get_db_client(current_user)
    _assert_exam_owner(client, current_user, exam_id)

    f_res = (
        client.table("exam_files")
        .select("*")
        .eq("id", file_id)
        .eq("exam_id", exam_id)
        .maybe_single()
        .execute()
    )
    if not f_res or not f_res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source paper file not found.",
        )

    file_row = f_res.data
    file_type = file_row["file_type"]
    storage_path = file_row["storage_path"]

    client.table("exam_files").update(
        {"processing_status": "processing", "error_message": None}
    ).eq("id", file_id).execute()

    try:
        raw_bytes = client.storage.from_(SOURCE_PAPER_BUCKET).download(storage_path)
    except Exception as exc:
        err_msg = f"Failed to download source paper from storage: {exc}"
        client.table("exam_files").update(
            {"processing_status": "failed", "error_message": err_msg[:1000]}
        ).eq("id", file_id).execute()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=err_msg,
        ) from exc

    docx_equations: list[ExtractedEquationDraft] = []
    try:
        if file_type == "pdf":
            raw_extraction = extract_pdf(raw_bytes)
        elif file_type == "docx":
            raw_extraction, docx_equations = extract_docx(raw_bytes)
        elif file_type == "doc":
            converted = convert_doc_to_docx(raw_bytes)
            raw_extraction, docx_equations = extract_docx(converted)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
    except ValueError as exc:
        client.table("exam_files").update(
            {"processing_status": "failed", "error_message": str(exc)[:1000]}
        ).eq("id", file_id).execute()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        err_msg = f"Unexpected document processing error: {exc}"
        client.table("exam_files").update(
            {"processing_status": "failed", "error_message": err_msg[:1000]}
        ).eq("id", file_id).execute()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=err_msg,
        ) from exc

    parsed = parse_blocks_into_questions(raw_extraction.blocks)
    all_warnings = list(raw_extraction.warnings) + list(parsed.warnings)

    # Stage extracted images under {exam_id}/staging/{file_id}/ (invisible to students via RLS).
    image_drafts: list[ExtractedImageDraft] = []
    for raw_img in raw_extraction.images:
        staging_path = f"{exam_id}/staging/{file_id}/{raw_img.filename}"
        signed_url = None
        try:
            client.storage.from_(QUESTION_IMAGE_BUCKET).upload(
                path=staging_path,
                file=raw_img.png_bytes,
                file_options={"content-type": "image/png", "upsert": "true"},
            )
            signed_url = _create_signed_url(client, QUESTION_IMAGE_BUCKET, staging_path)
        except Exception:
            all_warnings.append(f"Could not stage extracted image {raw_img.filename}.")
            staging_path = None  # type: ignore[assignment]

        # Attach image hint to the first question on the same page (or closest preceding).
        q_hint = None
        for q in parsed.questions:
            if q.page_number == raw_img.page_number:
                q_hint = q.question_number
                q.image_temp_ids.append(raw_img.temp_id)
                break
        if q_hint is None and parsed.questions:
            preceding = [q for q in parsed.questions if q.page_number <= raw_img.page_number]
            if preceding:
                q_hint = preceding[-1].question_number
                preceding[-1].image_temp_ids.append(raw_img.temp_id)

        image_drafts.append(
            ExtractedImageDraft(
                temp_id=raw_img.temp_id,
                filename=raw_img.filename,
                storage_path=staging_path,
                signed_url=signed_url,
                page_number=raw_img.page_number,
                width=raw_img.width,
                height=raw_img.height,
                question_number_hint=q_hint,
                source_location=raw_img.source_location,
            )
        )

    # Attach OMML equations detected in DOCX to the first question if not already matched inline.
    if docx_equations and parsed.questions:
        first_q = parsed.questions[0]
        existing_latex = {eq.latex_source for eq in first_q.equations}
        for eq in docx_equations:
            if eq.latex_source not in existing_latex:
                first_q.equations.append(
                    ExtractedEquationDraft(
                        position_token=f"[[EQ_{len(first_q.equations) + 1}]]",
                        latex_source=eq.latex_source,
                        source_type="docx_omml",
                    )
                )

    avg_conf = (
        round(
            sum(raw_extraction.ocr_confidences) / len(raw_extraction.ocr_confidences),
            2,
        )
        if raw_extraction.ocr_confidences
        else None
    )

    client.table("exam_files").update(
        {
            "processing_status": "completed",
            "ocr_used": raw_extraction.ocr_used,
            "avg_ocr_confidence": avg_conf,
            "extracted_questions_count": len(parsed.questions),
            "error_message": "; ".join(all_warnings)[:1000] if all_warnings else None,
            "processed_at": datetime.now(timezone.utc).isoformat(),
        }
    ).eq("id", file_id).execute()

    raw_preview = "\n\n".join(b.text for b in raw_extraction.blocks)[:2500]

    return ExtractionPreviewResponse(
        file_id=file_id,
        exam_id=exam_id,
        original_filename=file_row["original_filename"],
        file_type=file_type,
        processing_status="completed",
        ocr_available=is_tesseract_available(),
        libreoffice_available=is_libreoffice_available(),
        ocr_used=raw_extraction.ocr_used,
        avg_ocr_confidence=avg_conf,
        page_count=raw_extraction.page_count,
        headings=parsed.headings,
        pages=raw_extraction.pages,
        tables=raw_extraction.tables,
        images=image_drafts,
        questions=parsed.questions,
        warnings=all_warnings,
        raw_text_preview=raw_preview,
    )


def commit_extracted_questions(
    current_user: AuthenticatedUser,
    exam_id: str,
    file_id: str,
    payload: CommitExtractionRequest,
) -> CommitExtractionResponse:
    """Save faculty-reviewed extracted questions into Examora tables without duplicates."""
    client = _get_db_client(current_user)
    _assert_exam_owner(client, current_user, exam_id)

    try:
        if payload.replace_existing_extracted:
            client.table("questions").delete().eq("exam_id", exam_id).in_(
                "stem_source", ["pdf_text", "docx_text", "ocr"]
            ).execute()

        existing_rows = (
            client.table("questions")
            .select("id,stem_text,question_type,order_index")
            .eq("exam_id", exam_id)
            .order("order_index")
            .execute()
        ).data or []

        existing_keys = {
            (r["question_type"], _normalize_stem(r["stem_text"])) for r in existing_rows
        }
        next_index = (existing_rows[-1]["order_index"] + 1) if existing_rows else 0

        inserted_q = 0
        skipped_dup = 0
        attached_images = 0
        attached_equations = 0

        for item in payload.questions:
            dedup_key = (item.question_type, _normalize_stem(item.stem_text))
            if dedup_key in existing_keys:
                skipped_dup += 1
                continue
            existing_keys.add(dedup_key)

            q_res = (
                client.table("questions")
                .insert(
                    {
                        "exam_id": exam_id,
                        "order_index": next_index,
                        "question_type": item.question_type,
                        "stem_text": item.stem_text.strip(),
                        "stem_source": item.stem_source,
                        "ocr_confidence": item.ocr_confidence,
                        "marks": item.marks,
                    }
                )
                .execute()
            )
            q_row = (q_res.data or [None])[0]
            if not q_row:
                continue
            qid = q_row["id"]
            next_index += 1
            inserted_q += 1

            correct_opt_id = None
            if item.question_type == "mcq" and item.options:
                opt_rows = [
                    {
                        "question_id": qid,
                        "label": o.label,
                        "option_text": o.option_text.strip(),
                        "order_index": idx,
                    }
                    for idx, o in enumerate(item.options)
                ]
                inserted_opts = (
                    client.table("question_options").insert(opt_rows).execute()
                ).data or []
                label_to_id = {r["label"]: r["id"] for r in inserted_opts}
                for o in item.options:
                    if o.is_correct:
                        correct_opt_id = label_to_id.get(o.label)

            client.table("question_answer_keys").upsert(
                {
                    "question_id": qid,
                    "correct_option_id": correct_opt_id,
                },
                on_conflict="question_id",
            ).execute()

            for eq_idx, eq in enumerate(item.equations):
                client.table("question_equations").insert(
                    {
                        "question_id": qid,
                        "position_token": eq.position_token or f"[[EQ_{eq_idx + 1}]]",
                        "latex_source": eq.latex_source.strip(),
                        "source_type": eq.source_type,
                        "verification_status": "missing",
                        "order_index": eq_idx,
                    }
                ).execute()
                attached_equations += 1

            # Move approved staging images to RLS-compliant path {exam_id}/{question_id}/{name}.png
            for img_idx, staging_path in enumerate(item.staging_image_paths):
                if not staging_path.startswith(f"{exam_id}/staging/{file_id}/"):
                    continue
                try:
                    img_bytes = client.storage.from_(QUESTION_IMAGE_BUCKET).download(staging_path)
                    final_path = f"{exam_id}/{qid}/{uuid4().hex[:8]}.png"
                    client.storage.from_(QUESTION_IMAGE_BUCKET).upload(
                        path=final_path,
                        file=img_bytes,
                        file_options={"content-type": "image/png", "upsert": "false"},
                    )
                    client.table("question_images").insert(
                        {
                            "question_id": qid,
                            "storage_path": final_path,
                            "description_source": "manual",
                            "verification_status": "missing",
                            "color_safety_status": "unchecked",
                            "order_index": img_idx,
                        }
                    ).execute()
                    client.storage.from_(QUESTION_IMAGE_BUCKET).remove([staging_path])
                    attached_images += 1
                except Exception:
                    continue
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save reviewed extracted questions.",
        ) from exc

    return CommitExtractionResponse(
        exam_id=exam_id,
        file_id=file_id,
        inserted_questions=inserted_q,
        skipped_duplicates=skipped_dup,
        attached_images=attached_images,
        attached_equations=attached_equations,
        message=(
            f"Saved {inserted_q} question(s)"
            + (f", skipped {skipped_dup} duplicate(s)" if skipped_dup else "")
            + f", attached {attached_images} image(s) and {attached_equations} equation(s)."
        ),
    )
