import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

UserRole = Literal["faculty", "student", "admin"]
SelfRegisterRole = Literal["faculty", "student"]

BlindnessType = Literal[
    "none",
    "totally_blind",
    "low_vision",
    "colorblind_protanopia",
    "colorblind_deuteranopia",
    "colorblind_tritanopia",
    "achromatopsia",
    "low_vision_and_colorblind",
]

ContrastTheme = Literal[
    "standard",
    "high_contrast_dark",
    "yellow_on_black",
    "black_on_cream",
]

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email(value: str) -> str:
    normalized = value.strip().lower()
    if not _EMAIL_RE.match(normalized):
        raise ValueError("Enter a valid email address.")
    return normalized


def _validate_password_strength(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValueError("Password must include at least one letter and one number.")
    return value


class AccessibilityPreferencesInput(BaseModel):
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


class RegisterRequest(BaseModel):
    role: SelfRegisterRole
    full_name: str = Field(min_length=2, max_length=120)
    email: str
    password: str = Field(min_length=8, max_length=128)
    phone: str | None = Field(default=None, max_length=30)

    # Faculty fields (used when role == 'faculty')
    employee_id: str | None = Field(default=None, max_length=64)
    department: str | None = Field(default=None, max_length=120)
    designation: str | None = Field(default=None, max_length=120)
    institution: str | None = Field(default=None, max_length=160)
    bio: str | None = Field(default=None, max_length=1000)

    # Student fields (used when role == 'student')
    roll_number: str | None = Field(default=None, max_length=64)
    semester: str | None = Field(default=None, max_length=40)
    section: str | None = Field(default=None, max_length=40)
    extended_time_multiplier: float = Field(default=1.0, ge=1.0, le=3.0)
    accessibility: AccessibilityPreferencesInput = Field(
        default_factory=AccessibilityPreferencesInput
    )

    @field_validator("full_name")
    @classmethod
    def check_full_name(cls, v: str) -> str:
        trimmed = v.strip()
        if len(trimmed) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return trimmed

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return _validate_password_strength(v)

    @field_validator("roll_number", "employee_id", "phone", "department", "designation", "institution", "bio", "semester", "section")
    @classmethod
    def strip_optional_text(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed or None


class FacultyCreateStudentRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str
    roll_number: str = Field(min_length=1, max_length=64)
    phone: str | None = Field(default=None, max_length=30)
    course_id: str | None = None
    semester: str | None = Field(default=None, max_length=40)
    section: str | None = Field(default=None, max_length=40)
    subject_ids: list[str] = Field(default_factory=list)
    extended_time_multiplier: float = Field(default=1.0, ge=1.0, le=3.0)
    temporary_password: str | None = Field(default=None, max_length=128)
    accessibility: AccessibilityPreferencesInput = Field(
        default_factory=AccessibilityPreferencesInput
    )

    @field_validator("full_name", "roll_number")
    @classmethod
    def strip_required_text(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("This field is required.")
        return trimmed

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)

    @field_validator("temporary_password")
    @classmethod
    def check_temp_password(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        return _validate_password_strength(v)

    @field_validator("phone", "course_id", "semester", "section")
    @classmethod
    def strip_optional_text(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed or None


class ChangePasswordRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, v: str) -> str:
        return _validate_password_strength(v)


class ProfileSummary(BaseModel):
    id: str
    role: UserRole
    full_name: str
    email: str
    phone: str | None = None
    is_active: bool
    must_change_password: bool
    created_by: str | None = None
    created_at: str | None = None


class CurrentUserResponse(BaseModel):
    profile: ProfileSummary
    faculty_profile: dict | None = None
    student_profile: dict | None = None
    accessibility_profile: dict | None = None


class RegisterResponse(BaseModel):
    user_id: str
    email: str
    role: SelfRegisterRole
    full_name: str
    message: str


class ProvisionedStudentResponse(BaseModel):
    user_id: str
    email: str
    full_name: str
    roll_number: str
    must_change_password: bool
    temporary_password: str
    setup_instructions: str
    message: str


class ResetPasswordResponse(BaseModel):
    user_id: str
    must_change_password: bool
    temporary_password: str
    message: str


class ManagedStudentItem(BaseModel):
    id: str
    full_name: str
    email: str
    phone: str | None = None
    is_active: bool
    must_change_password: bool
    roll_number: str | None = None
    course_id: str | None = None
    course_name: str | None = None
    course_code: str | None = None
    semester: str | None = None
    section: str | None = None
    extended_time_multiplier: float | None = None
    subject_ids: list[str] = Field(default_factory=list)
    subject_names: list[str] = Field(default_factory=list)
    blindness_type: str | None = None
    contrast_theme: str | None = None
    voice_assistant_enabled: bool | None = None
    screen_reader_mode: bool | None = None
    typing_char_echo: bool | None = None
    font_scale: float | None = None
    avoid_color_diagrams: bool | None = None
    created_at: str | None = None


class AdminUserItem(BaseModel):
    id: str
    role: UserRole
    full_name: str
    email: str
    is_active: bool
    must_change_password: bool
    created_at: str | None = None
