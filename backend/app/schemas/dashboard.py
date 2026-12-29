from pydantic import BaseModel, Field, field_validator

from app.schemas.auth import BlindnessType, ContrastTheme


class UpdateStudentProfileRequest(BaseModel):
    """Permitted personal fields students may edit on their own profile."""

    full_name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)

    @field_validator("full_name")
    @classmethod
    def check_full_name(cls, v: str) -> str:
        trimmed = v.strip()
        if len(trimmed) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return trimmed

    @field_validator("phone")
    @classmethod
    def strip_phone(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed or None


class UpdateFacultyProfileRequest(BaseModel):
    """Permitted personal and academic/department fields for faculty."""

    full_name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    employee_id: str | None = Field(default=None, max_length=64)
    department: str | None = Field(default=None, max_length=120)
    designation: str | None = Field(default=None, max_length=120)
    institution: str | None = Field(default=None, max_length=160)
    bio: str | None = Field(default=None, max_length=1000)

    @field_validator("full_name")
    @classmethod
    def check_full_name(cls, v: str) -> str:
        trimmed = v.strip()
        if len(trimmed) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return trimmed

    @field_validator("phone", "employee_id", "department", "designation", "institution", "bio")
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed or None


class UpdateAccessibilityPreferencesRequest(BaseModel):
    """Full student_accessibility_profiles payload with DB constraint bounds."""

    blindness_type: BlindnessType = "none"
    accessibility_notes: str | None = Field(default=None, max_length=1000)
    voice_assistant_enabled: bool = False
    screen_reader_mode: bool = False
    typing_char_echo: bool = True
    speech_rate: float = Field(default=1.0, ge=0.5, le=2.0)
    speech_pitch: float = Field(default=1.0, ge=0.5, le=2.0)
    preferred_voice: str | None = Field(default=None, max_length=160)
    auto_describe_images: bool = True
    auto_read_math: bool = True
    font_scale: float = Field(default=1.0, ge=1.0, le=2.5)
    line_height: float = Field(default=1.5, ge=1.2, le=2.5)
    letter_spacing: float = Field(default=0.0, ge=0.0, le=0.25)
    contrast_theme: ContrastTheme = "standard"
    dyslexia_friendly_font: bool = False
    avoid_color_diagrams: bool = False

    @field_validator("accessibility_notes", "preferred_voice")
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed or None


class StudentAcademicSummary(BaseModel):
    roll_number: str | None = None
    course_name: str | None = None
    course_code: str | None = None
    semester: str | None = None
    section: str | None = None
    extended_time_multiplier: float = 1.0
    subjects: list[str] = Field(default_factory=list)


class StudentExamItem(BaseModel):
    id: str
    title: str
    subject_name: str | None = None
    exam_type: str
    duration_minutes: int
    total_marks: float
    scheduled_start: str | None = None
    scheduled_end: str | None = None
    attempt_status: str | None = None
    submitted_at: str | None = None


class StudentPublishedResultItem(BaseModel):
    attempt_id: str
    exam_id: str
    exam_title: str
    mcq_score: float
    descriptive_score: float
    total_score: float
    max_score: float
    overall_feedback: str | None = None
    published_at: str | None = None


class StudentDashboardSummary(BaseModel):
    assigned_count: int
    upcoming_count: int
    available_count: int
    completed_count: int
    published_results_count: int


class StudentDashboardResponse(BaseModel):
    academic: StudentAcademicSummary
    summary: StudentDashboardSummary
    upcoming_exams: list[StudentExamItem]
    available_exams: list[StudentExamItem]
    completed_exams: list[StudentExamItem]
    published_results: list[StudentPublishedResultItem]


class FacultyDashboardStats(BaseModel):
    total_students_managed: int
    total_exams_created: int
    draft_exams: int
    scheduled_exams: int
    published_exams: int
    upcoming_exams: int
    total_submissions: int


class FacultyExamItem(BaseModel):
    id: str
    title: str
    subject_name: str | None = None
    exam_type: str
    status: str
    duration_minutes: int
    total_marks: float
    scheduled_start: str | None = None
    scheduled_end: str | None = None
    latest_accessibility_score: float | None = None


class FacultySubmissionItem(BaseModel):
    attempt_id: str
    exam_id: str
    exam_title: str
    student_id: str
    student_name: str
    roll_number: str | None = None
    status: str
    submitted_at: str | None = None
    result_status: str | None = None


class FacultyDashboardResponse(BaseModel):
    stats: FacultyDashboardStats
    upcoming_exams: list[FacultyExamItem]
    recent_submissions: list[FacultySubmissionItem]
