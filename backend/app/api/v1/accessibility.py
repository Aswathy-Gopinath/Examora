from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, require_roles
from app.schemas.accessibility import (
    AccessibilityReportHistoryItem,
    AccessibilityReportResponse,
    PublishExamResponse,
)
from app.services.accessibility.service import (
    get_latest_accessibility_report,
    list_accessibility_history,
    publish_exam_if_eligible,
    run_exam_accessibility_analysis,
)

router = APIRouter(prefix="/faculty/exams", tags=["accessibility-validation"])


@router.post(
    "/{exam_id}/accessibility/analyze",
    response_model=AccessibilityReportResponse,
    summary="Run rule-based WCAG 2.2-aligned accessibility validation",
)
async def post_analyze_exam(
    exam_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> AccessibilityReportResponse:
    return run_exam_accessibility_analysis(current_user, exam_id)


@router.get(
    "/{exam_id}/accessibility/latest",
    response_model=AccessibilityReportResponse | None,
    summary="Get latest saved accessibility analysis report",
)
async def get_latest_report(
    exam_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> AccessibilityReportResponse | None:
    return get_latest_accessibility_report(current_user, exam_id)


@router.get(
    "/{exam_id}/accessibility/history",
    response_model=list[AccessibilityReportHistoryItem],
    summary="List historical accessibility analysis reports",
)
async def get_report_history(
    exam_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> list[AccessibilityReportHistoryItem]:
    return list_accessibility_history(current_user, exam_id)


@router.post(
    "/{exam_id}/publish",
    response_model=PublishExamResponse,
    summary="Revalidate and publish an examination if eligible",
)
async def post_publish_exam(
    exam_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("faculty", "admin")),
) -> PublishExamResponse:
    return publish_exam_if_eligible(current_user, exam_id)
