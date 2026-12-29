from dataclasses import dataclass, field

from app.schemas.accessibility import IssueCategory, IssueSeverity


@dataclass(frozen=True)
class ScoringRulesConfig:
    """Configurable category weights and severity deductions for accessibility scoring."""

    category_weights: dict[IssueCategory, float] = field(
        default_factory=lambda: {
            "document_structure": 15.0,
            "text_readability": 15.0,
            "images_and_diagrams": 25.0,
            "tables": 5.0,
            "mathematical_expressions": 20.0,
            "colour_accessibility": 10.0,
            "navigation_and_interaction": 10.0,
        }
    )
    severity_deductions: dict[IssueSeverity, float] = field(
        default_factory=lambda: {
            "critical": 35.0,
            "high": 20.0,
            "medium": 10.0,
            "low": 4.0,
        }
    )
    min_alt_text_chars: int = 5
    min_detailed_description_chars: int = 20
    low_ocr_confidence_threshold: float = 75.0
    warn_ocr_confidence_threshold: float = 90.0
    long_exam_heading_threshold: int = 5
    color_collapse_delta_threshold: float = 18.0
    contrast_min_ratio: float = 4.5


CATEGORY_LABELS: dict[IssueCategory, str] = {
    "document_structure": "Document Structure",
    "text_readability": "Text Readability",
    "images_and_diagrams": "Images and Diagrams",
    "tables": "Tables",
    "mathematical_expressions": "Mathematical Expressions",
    "colour_accessibility": "Colour Accessibility",
    "navigation_and_interaction": "Navigation and Interaction",
}

DEFAULT_RULES = ScoringRulesConfig()


def map_to_db_severity(severity: IssueSeverity) -> str:
    """Map rich severity (critical/high/medium/low) to DB CHECK values (critical/warning/info)."""
    if severity == "critical":
        return "critical"
    if severity in ("high", "medium"):
        return "warning"
    return "info"
