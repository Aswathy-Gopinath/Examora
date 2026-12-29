from typing import Literal

from pydantic import BaseModel, Field

ReviewAction = Literal["approve", "reject", "save_draft"]
ColorSafetyChoice = Literal["unchecked", "safe", "possible_issue", "confirmed_issue", "remediated"]


class VisualInterpretationDraft(BaseModel):
    """Structured factual response validated from Gemini Vision output."""

    short_alt_text: str = Field(min_length=1, max_length=300)
    detailed_description: str = Field(min_length=1, max_length=3000)
    labels_and_annotations: list[str] = Field(default_factory=list)
    numerical_values_and_trends: list[str] = Field(default_factory=list)
    uses_color_alone: bool = False
    color_dependent_details: str = Field(default="", max_length=1000)
    color_remediation_suggestion: str = Field(default="", max_length=1000)
    uncertainty_notes: str = Field(default="", max_length=1000)


class ImageReviewItem(BaseModel):
    id: str
    question_id: str
    question_number: int
    question_stem_preview: str
    storage_path: str
    signed_url: str | None = None
    alt_text_short: str | None = None
    description_detailed: str | None = None
    description_source: str
    verification_status: str
    color_safety_status: str
    color_safety_notes: str | None = None
    reviewed_by: str | None = None
    reviewed_at: str | None = None
    gemini_configured: bool = False


class GenerateImageDescriptionResponse(BaseModel):
    image: ImageReviewItem
    cached: bool
    model_used: str | None = None
    structured_draft: VisualInterpretationDraft | None = None
    message: str


class ReviewImageRequest(BaseModel):
    action: ReviewAction
    alt_text_short: str | None = Field(default=None, max_length=300)
    description_detailed: str | None = Field(default=None, max_length=3000)
    color_safety_status: ColorSafetyChoice | None = None
    color_safety_notes: str | None = Field(default=None, max_length=1500)


class StudentVerifiedImageItem(BaseModel):
    id: str
    question_id: str
    signed_url: str | None = None
    is_verified: bool
    alt_text_short: str | None = None
    description_detailed: str | None = None
    spoken_narration: str
    color_safety_status: str
