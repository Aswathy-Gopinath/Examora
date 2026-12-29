from typing import Literal

from pydantic import BaseModel, Field

OptionLabel = Literal["A", "B", "C", "D", "E", "F"]
StemSource = Literal["pdf_text", "docx_text", "ocr"]
EquationSource = Literal["docx_omml", "ocr_draft", "manual"]


class ExtractedEquationDraft(BaseModel):
    position_token: str
    latex_source: str
    source_type: EquationSource = "ocr_draft"


class ExtractedOptionDraft(BaseModel):
    label: OptionLabel
    option_text: str


class ExtractedImageDraft(BaseModel):
    temp_id: str
    filename: str
    storage_path: str | None = None
    signed_url: str | None = None
    page_number: int = 1
    width: int | None = None
    height: int | None = None
    question_number_hint: int | None = None
    source_location: str | None = None
    alt_text_short: str | None = None


class ExtractedTableDraft(BaseModel):
    page_number: int = 1
    rows: list[list[str]] = Field(default_factory=list)
    question_number_hint: int | None = None


class ExtractedPageSummary(BaseModel):
    page_number: int
    char_count: int
    is_scanned: bool = False
    ocr_used: bool = False
    ocr_confidence: float | None = None
    image_count: int = 0
    table_count: int = 0
    warning: str | None = None


class ExtractedQuestionDraft(BaseModel):
    temp_id: str
    question_number: int
    question_type: Literal["mcq", "descriptive"] = "descriptive"
    stem_text: str
    stem_source: StemSource = "pdf_text"
    page_number: int = 1
    source_location: str | None = None
    marks: float = Field(default=1.0, gt=0)
    ocr_confidence: float | None = None
    heading: str | None = None
    options: list[ExtractedOptionDraft] = Field(default_factory=list)
    equations: list[ExtractedEquationDraft] = Field(default_factory=list)
    image_temp_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ExtractionPreviewResponse(BaseModel):
    file_id: str
    exam_id: str
    original_filename: str
    file_type: str
    processing_status: str
    ocr_available: bool
    libreoffice_available: bool
    ocr_used: bool
    avg_ocr_confidence: float | None = None
    page_count: int
    headings: list[str] = Field(default_factory=list)
    pages: list[ExtractedPageSummary] = Field(default_factory=list)
    tables: list[ExtractedTableDraft] = Field(default_factory=list)
    images: list[ExtractedImageDraft] = Field(default_factory=list)
    questions: list[ExtractedQuestionDraft] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    raw_text_preview: str = ""


class ApprovedEquationInput(BaseModel):
    position_token: str
    latex_source: str = Field(min_length=1, max_length=2000)
    source_type: EquationSource = "manual"


class ApprovedOptionInput(BaseModel):
    label: OptionLabel
    option_text: str = Field(min_length=1, max_length=1000)
    is_correct: bool = False


class ApprovedQuestionInput(BaseModel):
    question_type: Literal["mcq", "descriptive"] = "descriptive"
    stem_text: str = Field(min_length=1, max_length=5000)
    stem_source: StemSource = "pdf_text"
    marks: float = Field(default=1.0, gt=0, le=200)
    ocr_confidence: float | None = Field(default=None, ge=0, le=100)
    options: list[ApprovedOptionInput] = Field(default_factory=list)
    equations: list[ApprovedEquationInput] = Field(default_factory=list)
    staging_image_paths: list[str] = Field(default_factory=list)


class CommitExtractionRequest(BaseModel):
    questions: list[ApprovedQuestionInput] = Field(min_length=1)
    replace_existing_extracted: bool = False


class CommitExtractionResponse(BaseModel):
    exam_id: str
    file_id: str
    inserted_questions: int
    skipped_duplicates: int
    attached_images: int
    attached_equations: int
    message: str


class IngestionCapabilitiesResponse(BaseModel):
    tesseract_available: bool
    libreoffice_available: bool
    supported_types: list[str]
