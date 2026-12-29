from datetime import datetime, timezone

from fastapi import HTTPException, status
from postgrest.exceptions import APIError as PostgrestAPIError

from app.core.security import AuthenticatedUser
from app.schemas.accessibility import (
    AccessibilityIssueItem,
    AccessibilityReportHistoryItem,
    AccessibilityReportResponse,
    CategoryScoreItem,
    NotEvaluatedCheck,
    PublishExamResponse,
    StudentReadinessItem,
)
from app.services.accessibility.analyzer import evaluate_exam_accessibility
from app.services.accessibility.color_check import ImageColorAnalysis, analyze_image_color_safety
from app.services.exams import (
    QUESTION_IMAGE_BUCKET,
    _assert_exam_owner,
    _get_db_client,
)


def _validation_status(publish_eligible: bool, critical_count: int) -> str:
    if publish_eligible:
        return "eligible_to_publish"
    if critical_count > 0:
        return "blocked_critical"
    return "needs_fixes"


def _load_assigned_students(client, exam_id: str) -> list[dict]:
    assigns = (
        client.table("exam_assignments")
        .select("course_id,student_id")
        .eq("exam_id", exam_id)
        .execute()
    ).data or []
    student_ids = {r["student_id"] for r in assigns if r.get("student_id")}
    course_ids = [r["course_id"] for r in assigns if r.get("course_id")]
    if course_ids:
        sp_course = (
            client.table("student_profiles")
            .select("user_id")
            .in_("course_id", course_ids)
            .execute()
        ).data or []
        student_ids.update(r["user_id"] for r in sp_course)

    if not student_ids:
        return []
    ids_list = list(student_ids)

    p_map = {
        r["id"]: r
        for r in (
            client.table("profiles")
            .select("id,full_name")
            .in_("id", ids_list)
            .execute()
        ).data
        or []
    }
    sp_map = {
        r["user_id"]: r
        for r in (
            client.table("student_profiles")
            .select("user_id,roll_number")
            .in_("user_id", ids_list)
            .execute()
        ).data
        or []
    }
    ap_map = {
        r["student_id"]: r
        for r in (
            client.table("student_accessibility_profiles")
            .select("student_id,blindness_type")
            .in_("student_id", ids_list)
            .execute()
        ).data
        or []
    }

    return [
        {
            "student_id": sid,
            "full_name": p_map.get(sid, {}).get("full_name", "Student"),
            "roll_number": sp_map.get(sid, {}).get("roll_number"),
            "blindness_type": ap_map.get(sid, {}).get("blindness_type", "none"),
        }
        for sid in ids_list
    ]


def run_exam_accessibility_analysis(
    current_user: AuthenticatedUser,
    exam_id: str,
) -> AccessibilityReportResponse:
    """Run server-side rule-based validation, save report snapshot + issues, and update exam summary."""
    client = _get_db_client(current_user)
    exam = _assert_exam_owner(client, current_user, exam_id)

    try:
        questions = (
            client.table("questions")
            .select("*")
            .eq("exam_id", exam_id)
            .order("order_index")
            .execute()
        ).data or []
        q_ids = [q["id"] for q in questions]

        options_by_q: dict[str, list[dict]] = {}
        keys_by_q: dict[str, dict] = {}
        images_by_q: dict[str, list[dict]] = {}
        equations_by_q: dict[str, list[dict]] = {}
        color_analyses: dict[str, ImageColorAnalysis] = {}

        if q_ids:
            for r in (
                client.table("question_options").select("*").in_("question_id", q_ids).execute()
            ).data or []:
                options_by_q.setdefault(r["question_id"], []).append(r)

            for r in (
                client.table("question_answer_keys").select("*").in_("question_id", q_ids).execute()
            ).data or []:
                keys_by_q[r["question_id"]] = r

            for r in (
                client.table("question_images").select("*").in_("question_id", q_ids).execute()
            ).data or []:
                images_by_q.setdefault(r["question_id"], []).append(r)
                # Run real pixel-level color-blindness simulation heuristic.
                try:
                    raw_img = client.storage.from_(QUESTION_IMAGE_BUCKET).download(r["storage_path"])
                    analysis = analyze_image_color_safety(raw_img)
                    color_analyses[r["id"]] = analysis
                    if r.get("color_safety_status") == "unchecked":
                        new_cs = "possible_issue" if analysis.possible_color_reliance else "safe"
                        client.table("question_images").update(
                            {"color_safety_status": new_cs, "color_safety_notes": analysis.note}
                        ).eq("id", r["id"]).execute()
                except Exception:
                    pass

            for r in (
                client.table("question_equations").select("*").in_("question_id", q_ids).execute()
            ).data or []:
                equations_by_q.setdefault(r["question_id"], []).append(r)

        files = (
            client.table("exam_files").select("*").eq("exam_id", exam_id).execute()
        ).data or []
        assigned_students = _load_assigned_students(client, exam_id)
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to fetch exam content for accessibility analysis.",
        ) from exc

    output = evaluate_exam_accessibility(
        exam=exam,
        questions=questions,
        options_by_q=options_by_q,
        keys_by_q=keys_by_q,
        images_by_q=images_by_q,
        equations_by_q=equations_by_q,
        files=files,
        assigned_students=assigned_students,
        image_color_analyses=color_analyses,
    )

    threshold = float(exam.get("publish_threshold") or 97.0)
    snapshot_meta = {
        "categories": [c.model_dump() for c in output.categories],
        "student_readiness": [s.model_dump() for s in output.student_readiness],
        "not_evaluated_checks": [n.model_dump() for n in output.not_evaluated_checks],
        "rich_issues": [i.model_dump() for i in output.issues],
    }

    try:
        rep_res = (
            client.table("accessibility_reports")
            .insert(
                {
                    "exam_id": exam_id,
                    "overall_score": output.overall_score,
                    "readability_score": output.readability_score,
                    "image_score": output.image_score,
                    "math_score": output.math_score,
                    "color_safety_score": output.color_safety_score,
                    "compatibility_score": output.compatibility_score,
                    "threshold_applied": threshold,
                    "critical_issue_count": output.critical_issue_count,
                    "publish_eligible": output.publish_eligible,
                    "is_wcag_certified": False,
                    "student_scores_json": snapshot_meta,
                    "created_by": current_user.id,
                }
            )
            .execute()
        )
        rep_row = (rep_res.data or [None])[0]
        if not rep_row:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Accessibility report could not be saved.",
            )
        report_id = rep_row["id"]

        if output.issues:
            issue_rows = [
                {
                    "report_id": report_id,
                    "question_id": iss.question_id,
                    "target_type": iss.target_type,
                    "target_id": iss.target_id,
                    "severity": iss.db_severity,
                    "category": iss.category,
                    "affected_groups": iss.affected_groups,
                    "message": f"[{iss.severity.upper()}] {iss.title}: {iss.description}",
                    "suggestion": iss.recommendation,
                    "points_impact": iss.points_impact,
                    "is_resolved": False,
                }
                for iss in output.issues
            ]
            client.table("accessibility_issues").insert(issue_rows).execute()

        # Sync authoritative summary on exams (preserve published/archived status).
        exam_update = {
            "latest_accessibility_score": output.overall_score,
            "critical_issue_count": output.critical_issue_count,
        }
        if exam.get("status") not in ("published", "archived"):
            exam_update["status"] = (
                "ready_to_publish" if output.publish_eligible else "needs_fixes"
            )
        client.table("exams").update(exam_update).eq("id", exam_id).execute()
    except HTTPException:
        raise
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to persist accessibility analysis report.",
        ) from exc

    return AccessibilityReportResponse(
        report_id=report_id,
        exam_id=exam_id,
        exam_title=exam["title"],
        overall_score=output.overall_score,
        publish_threshold=threshold,
        critical_issue_count=output.critical_issue_count,
        publish_eligible=output.publish_eligible,
        is_wcag_certified=False,
        validation_status=_validation_status(output.publish_eligible, output.critical_issue_count),  # type: ignore[arg-type]
        categories=output.categories,
        issues=output.issues,
        student_readiness=output.student_readiness,
        not_evaluated_checks=output.not_evaluated_checks,
        created_at=rep_row.get("created_at"),
    )


def get_latest_accessibility_report(
    current_user: AuthenticatedUser,
    exam_id: str,
) -> AccessibilityReportResponse | None:
    client = _get_db_client(current_user)
    exam = _assert_exam_owner(client, current_user, exam_id)

    res = (
        client.table("accessibility_reports")
        .select("*")
        .eq("exam_id", exam_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    ).data or []
    if not res:
        return None
    row = res[0]
    meta = row.get("student_scores_json") or {}
    crit = int(row.get("critical_issue_count") or 0)
    eligible = bool(row.get("publish_eligible"))

    return AccessibilityReportResponse(
        report_id=row["id"],
        exam_id=exam_id,
        exam_title=exam["title"],
        overall_score=float(row["overall_score"]),
        publish_threshold=float(row["threshold_applied"]),
        critical_issue_count=crit,
        publish_eligible=eligible,
        is_wcag_certified=False,
        validation_status=_validation_status(eligible, crit),  # type: ignore[arg-type]
        categories=[CategoryScoreItem(**c) for c in meta.get("categories", [])],
        issues=[AccessibilityIssueItem(**i) for i in meta.get("rich_issues", [])],
        student_readiness=[StudentReadinessItem(**s) for s in meta.get("student_readiness", [])],
        not_evaluated_checks=[NotEvaluatedCheck(**n) for n in meta.get("not_evaluated_checks", [])],
        created_at=row.get("created_at"),
    )


def list_accessibility_history(
    current_user: AuthenticatedUser,
    exam_id: str,
) -> list[AccessibilityReportHistoryItem]:
    client = _get_db_client(current_user)
    _assert_exam_owner(client, current_user, exam_id)

    rows = (
        client.table("accessibility_reports")
        .select("id,overall_score,threshold_applied,critical_issue_count,publish_eligible,created_at")
        .eq("exam_id", exam_id)
        .order("created_at", desc=True)
        .limit(20)
        .execute()
    ).data or []
    return [
        AccessibilityReportHistoryItem(
            report_id=r["id"],
            overall_score=float(r["overall_score"]),
            threshold_applied=float(r["threshold_applied"]),
            critical_issue_count=int(r.get("critical_issue_count") or 0),
            publish_eligible=bool(r.get("publish_eligible")),
            created_at=r.get("created_at"),
        )
        for r in rows
    ]


def publish_exam_if_eligible(
    current_user: AuthenticatedUser,
    exam_id: str,
) -> PublishExamResponse:
    """Re-run accessibility validation server-side and publish only when eligible.

    Database trigger enforce_exam_publish_gate() re-verifies every condition independently.
    """
    report = run_exam_accessibility_analysis(current_user, exam_id)
    if not report.publish_eligible:
        blockers = [i.title for i in report.issues if i.severity == "critical"]
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": (
                    f"Examination cannot be published: score {report.overall_score}% "
                    f"(required {report.publish_threshold}%) with "
                    f"{report.critical_issue_count} critical unresolved issue(s)."
                ),
                "overall_score": report.overall_score,
                "publish_threshold": report.publish_threshold,
                "critical_issue_count": report.critical_issue_count,
                "blockers": blockers,
            },
        )

    client = _get_db_client(current_user)
    now_iso = datetime.now(timezone.utc).isoformat()
    try:
        client.table("exams").update(
            {"status": "published", "published_at": now_iso}
        ).eq("id", exam_id).execute()
    except PostgrestAPIError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Database publish gate rejected publication: {exc}",
        ) from exc

    return PublishExamResponse(
        exam_id=exam_id,
        status="published",
        overall_score=report.overall_score,
        publish_threshold=report.publish_threshold,
        published_at=now_iso,
        message="Examination passed accessibility validation and is now published.",
    )
