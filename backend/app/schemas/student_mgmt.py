from pydantic import BaseModel, Field, field_validator

from app.schemas.auth import AccessibilityPreferencesInput


class CreateCourseRequest(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=160)
    academic_year: str | None = Field(default=None, max_length=40)
    description: str | None = Field(default=None, max_length=500)

    @field_validator("code", "name")
    @classmethod
    def strip_required(cls, v: str) -> str:
        trimmed = v.strip()
        if len(trimmed) < 2:
            raise ValueError("Must be at least 2 characters.")
        return trimmed

    @field_validator("academic_year", "description")
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed or None


class CourseItem(BaseModel):
    id: str
    code: str
    name: str
    academic_year: str | None = None
    description: str | None = None


class CreateSubjectRequest(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=160)
    course_id: str | None = None
    description: str | None = Field(default=None, max_length=500)

    @field_validator("code", "name")
    @classmethod
    def strip_required(cls, v: str) -> str:
        trimmed = v.strip()
        if len(trimmed) < 2:
            raise ValueError("Must be at least 2 characters.")
        return trimmed

    @field_validator("course_id", "description")
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed or None


class SubjectItem(BaseModel):
    id: str
    course_id: str | None = None
    code: str
    name: str
    description: str | None = None


class UpdateManagedStudentRequest(BaseModel):
    """Permitted fields faculty may update for a linked student."""

    full_name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    roll_number: str = Field(min_length=1, max_length=64)
    course_id: str | None = None
    semester: str | None = Field(default=None, max_length=40)
    section: str | None = Field(default=None, max_length=40)
    extended_time_multiplier: float = Field(default=1.0, ge=1.0, le=3.0)
    subject_ids: list[str] | None = None
    accessibility: AccessibilityPreferencesInput | None = None

    @field_validator("full_name")
    @classmethod
    def check_full_name(cls, v: str) -> str:
        trimmed = v.strip()
        if len(trimmed) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return trimmed

    @field_validator("roll_number")
    @classmethod
    def check_roll_number(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Roll number is required.")
        return trimmed

    @field_validator("phone", "course_id", "semester", "section")
    @classmethod
    def strip_optional(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed or None


class StudentDetailResponse(BaseModel):
    id: str
    full_name: str
    email: str
    phone: str | None = None
    is_active: bool
    must_change_password: bool
    created_at: str | None = None
    roll_number: str | None = None
    course_id: str | None = None
    course_name: str | None = None
    course_code: str | None = None
    semester: str | None = None
    section: str | None = None
    extended_time_multiplier: float = 1.0
    relationship_type: str | None = None
    subjects: list[SubjectItem] = Field(default_factory=list)
    accessibility: dict | None = None
