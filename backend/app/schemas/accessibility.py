from typing import Literal

from pydantic import BaseModel, Field

IssueSeverity = Literal["critical", "high", "medium", "low"]
IssueCategory = Literal[
    "document_structure",
    "text_readability",
    "images_and_diagrams",
    "tables",
    "mathematical_expressions",
    "colour_accessibility",
    "navigation_and_interaction",
]


class AccessibilityIssueItem(BaseModel):
    id: str | None = None
    title: str
    description: str
    category: IssueCategory
    severity: IssueSeverity
    db_severity: Literal["critical", "warning", "info"]
    affected_groups: list[str] = Field(default_factory=list)
    question_id: str | None = None
    question_number: int | None = None
    page_number: int | None = None
    target_type: Literal["exam", "question", "option", "image", "equation", "file"] = "exam"
    target_id: str | None = None
    recommendation: str
    requires_manual_verification: bool = False
    wcag_reference: str | None = None
    points_impact: float = 0.0
    is_resolved: bool = False


class CategoryScoreItem(BaseModel):
    category: IssueCategory
    label: str
    weight: float
    score: float
    issue_count: int
    critical_count: int


class StudentReadinessItem(BaseModel):
    student_id: str
    full_name: str
    roll_number: str | None = None
    blindness_type: str
    readiness_score: float
    blocking_issues_count: int
    notes: list[str] = Field(default_factory=list)


class NotEvaluatedCheck(BaseModel):
    check_name: str
    category: IssueCategory
    reason: str
    manual_action: str


class AccessibilityReportResponse(BaseModel):
    report_id: str
    exam_id: str
    exam_title: str
    overall_score: float
    publish_threshold: float
    critical_issue_count: int
    publish_eligible: bool
    is_wcag_certified: bool = False
    disclaimer: str = (
        "This score is an internal automated and human-verified readiness metric. "
        "It is NOT proof of complete WCAG 2.2 compliance; manual testing with assistive technologies is still required."
    )
    validation_status: Literal["eligible_to_publish", "needs_fixes", "blocked_critical"]
    categories: list[CategoryScoreItem] = Field(default_factory=list)
    issues: list[AccessibilityIssueItem] = Field(default_factory=list)
    student_readiness: list[StudentReadinessItem] = Field(default_factory=list)
    not_evaluated_checks: list[NotEvaluatedCheck] = Field(default_factory=list)
    created_at: str | None = None


class AccessibilityReportHistoryItem(BaseModel):
    report_id: str
    overall_score: float
    threshold_applied: float
    critical_issue_count: int
    publish_eligible: bool
    created_at: str | None = None


class PublishExamResponse(BaseModel):
    exam_id: str
    status: str
    overall_score: float
    publish_threshold: float
    published_at: str | None = None
    message: str
