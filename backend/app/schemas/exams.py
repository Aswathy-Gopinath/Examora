from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

ExamType = Literal["mcq", "descriptive", "mixed"]
CreationSource = Literal["manual", "file_upload"]
ResultsReleaseMode = Literal["instant_mcq", "manual_publish"]
QuestionType = Literal["mcq", "descriptive"]
OptionLabel = Literal["A", "B", "C", "D", "E", "F"]


class CreateExamRequest(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    subject_id: str
    description: str | None = Field(default=None, max_length=1500)
    instructions: str | None = Field(default=None, max_length=3000)
    exam_type: ExamType = "mcq"
    creation_source: CreationSource = "manual"
    duration_minutes: int = Field(default=60, gt=0, le=600)
    total_marks: float = Field(default=0, ge=0, le=1000)
    publish_threshold: float = Field(default=97.0, ge=97.0, le=98.0)
    results_release_mode: ResultsReleaseMode = "manual_publish"
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    course_ids: list[str] = Field(default_factory=list)
    student_ids: list[str] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def check_title(cls, v: str) -> str:
        trimmed = v.strip()
        if len(trimmed) < 2:
            raise ValueError("Examination title must be at least 2 characters.")
        return trimmed

    @field_validator("description", "instructions")
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed or None

    @model_validator(mode="after")
    def check_schedule_window(self) -> "CreateExamRequest":
        if (
            self.scheduled_start is not None
            and self.scheduled_end is not None
            and self.scheduled_end <= self.scheduled_start
        ):
            raise ValueError("Scheduled end time must be after scheduled start time.")
        return self


class UpdateExamRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    subject_id: str | None = None
    description: str | None = Field(default=None, max_length=1500)
    instructions: str | None = Field(default=None, max_length=3000)
    exam_type: ExamType | None = None
    creation_source: CreationSource | None = None
    duration_minutes: int | None = Field(default=None, gt=0, le=600)
    total_marks: float | None = Field(default=None, ge=0, le=1000)
    publish_threshold: float | None = Field(default=None, ge=97.0, le=98.0)
    results_release_mode: ResultsReleaseMode | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    course_ids: list[str] | None = None
    student_ids: list[str] | None = None

    @field_validator("title")
    @classmethod
    def check_title(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        if len(trimmed) < 2:
            raise ValueError("Examination title must be at least 2 characters.")
        return trimmed

    @model_validator(mode="after")
    def check_schedule_window(self) -> "UpdateExamRequest":
        if (
            self.scheduled_start is not None
            and self.scheduled_end is not None
            and self.scheduled_end <= self.scheduled_start
        ):
            raise ValueError("Scheduled end time must be after scheduled start time.")
        return self


class QuestionOptionInput(BaseModel):
    label: OptionLabel
    option_text: str = Field(min_length=1, max_length=1000)
    latex_source: str | None = Field(default=None, max_length=1000)
    is_correct: bool = False

    @field_validator("option_text")
    @classmethod
    def strip_text(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Option text is required.")
        return trimmed


class QuestionInput(BaseModel):
    question_type: QuestionType = "mcq"
    stem_text: str = Field(min_length=1, max_length=5000)
    marks: float = Field(default=1.0, gt=0, le=200)
    options: list[QuestionOptionInput] = Field(default_factory=list)
    explanation: str | None = Field(default=None, max_length=2000)
    grading_rubric: str | None = Field(default=None, max_length=2000)

    @field_validator("stem_text")
    @classmethod
    def strip_stem(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Question text is required.")
        return trimmed

    @model_validator(mode="after")
    def validate_mcq_options(self) -> "QuestionInput":
        if self.question_type == "mcq" and self.options:
            labels = [o.label for o in self.options]
            if len(labels) != len(set(labels)):
                raise ValueError("MCQ option labels must be unique.")
            correct_count = sum(1 for o in self.options if o.is_correct)
            if correct_count > 1:
                raise ValueError("Only one MCQ option can be marked correct.")
        return self


class ReorderQuestionsRequest(BaseModel):
    question_ids: list[str] = Field(min_length=1)


class EquationInput(BaseModel):
    position_token: str | None = Field(default=None, max_length=40)
    latex_source: str = Field(min_length=1, max_length=2000)
    speech_text: str | None = Field(default=None, max_length=2000)
    speech_override: bool = False
    verified: bool = False

    @field_validator("latex_source")
    @classmethod
    def strip_latex(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("LaTeX equation is required.")
        return trimmed


class UpdateImageDescriptionRequest(BaseModel):
    alt_text_short: str | None = Field(default=None, max_length=300)
    description_detailed: str | None = Field(default=None, max_length=3000)
    verified: bool = False


class ExamFileItem(BaseModel):
    id: str
    exam_id: str
    original_filename: str
    file_type: str
    mime_type: str | None = None
    file_size_bytes: int | None = None
    storage_path: str
    processing_status: str
    signed_url: str | None = None
    created_at: str | None = None


class QuestionOptionItem(BaseModel):
    id: str
    label: str
    option_text: str
    latex_source: str | None = None
    order_index: int
    is_correct: bool = False


class QuestionImageItem(BaseModel):
    id: str
    storage_path: str
    alt_text_short: str | None = None
    description_detailed: str | None = None
    description_source: str
    verification_status: str
    color_safety_status: str
    order_index: int
    signed_url: str | None = None


class QuestionEquationItem(BaseModel):
    id: str
    position_token: str
    latex_source: str
    mathml: str | None = None
    speech_text: str | None = None
    speech_override: bool
    verification_status: str
    order_index: int


class QuestionItem(BaseModel):
    id: str
    exam_id: str
    order_index: int
    question_type: str
    stem_text: str
    stem_source: str
    marks: float
    explanation: str | None = None
    grading_rubric: str | None = None
    options: list[QuestionOptionItem] = Field(default_factory=list)
    images: list[QuestionImageItem] = Field(default_factory=list)
    equations: list[QuestionEquationItem] = Field(default_factory=list)


class ExamListItem(BaseModel):
    id: str
    title: str
    subject_id: str
    subject_name: str | None = None
    exam_type: str
    creation_source: str
    status: str
    duration_minutes: int
    total_marks: float
    publish_threshold: float
    latest_accessibility_score: float | None = None
    critical_issue_count: int = 0
    results_release_mode: str
    scheduled_start: str | None = None
    scheduled_end: str | None = None
    question_count: int = 0
    file_count: int = 0
    created_at: str | None = None
    updated_at: str | None = None


class ExamDetailResponse(BaseModel):
    id: str
    title: str
    subject_id: str
    subject_name: str | None = None
    description: str | None = None
    instructions: str | None = None
    exam_type: str
    creation_source: str
    status: str
    duration_minutes: int
    total_marks: float
    computed_marks_sum: float = 0.0
    publish_threshold: float
    latest_accessibility_score: float | None = None
    critical_issue_count: int = 0
    results_release_mode: str
    scheduled_start: str | None = None
    scheduled_end: str | None = None
    published_at: str | None = None
    course_ids: list[str] = Field(default_factory=list)
    student_ids: list[str] = Field(default_factory=list)
    files: list[ExamFileItem] = Field(default_factory=list)
    questions: list[QuestionItem] = Field(default_factory=list)
    created_at: str | None = None
    updated_at: str | None = None
