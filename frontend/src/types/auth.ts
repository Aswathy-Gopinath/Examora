export type UserRole = 'faculty' | 'student' | 'admin'
export type SelfRegisterRole = 'faculty' | 'student'

export type BlindnessType =
  | 'none'
  | 'totally_blind'
  | 'low_vision'
  | 'colorblind_protanopia'
  | 'colorblind_deuteranopia'
  | 'colorblind_tritanopia'
  | 'achromatopsia'
  | 'low_vision_and_colorblind'

export type ContrastTheme =
  | 'standard'
  | 'high_contrast_dark'
  | 'yellow_on_black'
  | 'black_on_cream'

export interface AccessibilityPreferencesInput {
  blindness_type: BlindnessType
  accessibility_notes?: string | null
  voice_assistant_enabled: boolean
  screen_reader_mode: boolean
  typing_char_echo: boolean
  speech_rate: number
  speech_pitch: number
  preferred_voice?: string | null
  auto_describe_images: boolean
  auto_read_math: boolean
  font_scale: number
  line_height: number
  letter_spacing: number
  contrast_theme: ContrastTheme
  dyslexia_friendly_font: boolean
  avoid_color_diagrams: boolean
}

export interface ProfileSummary {
  id: string
  role: UserRole
  full_name: string
  email: string
  phone?: string | null
  is_active: boolean
  must_change_password: boolean
  created_by?: string | null
  created_at?: string | null
}

export interface FacultyProfile {
  user_id: string
  employee_id?: string | null
  department?: string | null
  designation?: string | null
  institution?: string | null
  bio?: string | null
  profile_completed?: boolean
}

export interface StudentProfile {
  user_id: string
  roll_number: string
  course_id?: string | null
  semester?: string | null
  section?: string | null
  extended_time_multiplier?: number
  profile_completed?: boolean
}

export interface AccessibilityProfile extends AccessibilityPreferencesInput {
  student_id: string
}

export interface CurrentUserResponse {
  profile: ProfileSummary
  faculty_profile: FacultyProfile | null
  student_profile: StudentProfile | null
  accessibility_profile: AccessibilityProfile | null
}

export interface RegisterPayload {
  role: SelfRegisterRole
  full_name: string
  email: string
  password: string
  phone?: string | null
  employee_id?: string | null
  department?: string | null
  designation?: string | null
  institution?: string | null
  bio?: string | null
  roll_number?: string | null
  semester?: string | null
  section?: string | null
  extended_time_multiplier?: number
  accessibility?: AccessibilityPreferencesInput
}

export interface RegisterResponse {
  user_id: string
  email: string
  role: SelfRegisterRole
  full_name: string
  message: string
}

export interface FacultyCreateStudentPayload {
  full_name: string
  email: string
  roll_number: string
  phone?: string | null
  course_id?: string | null
  semester?: string | null
  section?: string | null
  subject_ids?: string[]
  extended_time_multiplier?: number
  temporary_password?: string | null
  accessibility: AccessibilityPreferencesInput
}

export interface ProvisionedStudentResponse {
  user_id: string
  email: string
  full_name: string
  roll_number: string
  must_change_password: boolean
  temporary_password: string
  setup_instructions: string
  message: string
}

export interface ResetPasswordResponse {
  user_id: string
  must_change_password: boolean
  temporary_password: string
  message: string
}

export interface ManagedStudentItem {
  id: string
  full_name: string
  email: string
  phone?: string | null
  is_active: boolean
  must_change_password: boolean
  roll_number?: string | null
  course_id?: string | null
  course_name?: string | null
  course_code?: string | null
  semester?: string | null
  section?: string | null
  extended_time_multiplier?: number | null
  subject_ids?: string[]
  subject_names?: string[]
  blindness_type?: string | null
  contrast_theme?: string | null
  voice_assistant_enabled?: boolean | null
  screen_reader_mode?: boolean | null
  typing_char_echo?: boolean | null
  font_scale?: number | null
  avoid_color_diagrams?: boolean | null
  created_at?: string | null
}

export interface CourseItem {
  id: string
  code: string
  name: string
  academic_year?: string | null
  description?: string | null
}

export interface SubjectItem {
  id: string
  course_id?: string | null
  code: string
  name: string
  description?: string | null
}

export interface StudentDetailResponse {
  id: string
  full_name: string
  email: string
  phone?: string | null
  is_active: boolean
  must_change_password: boolean
  created_at?: string | null
  roll_number?: string | null
  course_id?: string | null
  course_name?: string | null
  course_code?: string | null
  semester?: string | null
  section?: string | null
  extended_time_multiplier: number
  relationship_type?: string | null
  subjects: SubjectItem[]
  accessibility: AccessibilityPreferencesInput | null
}

export interface UpdateManagedStudentPayload {
  full_name: string
  phone?: string | null
  roll_number: string
  course_id?: string | null
  semester?: string | null
  section?: string | null
  extended_time_multiplier: number
  subject_ids: string[]
  accessibility: AccessibilityPreferencesInput
}

export interface StudentFilterParams {
  search?: string
  course_id?: string
  semester?: string
  section?: string
  is_active?: boolean
}

export interface AdminUserItem {
  id: string
  role: UserRole
  full_name: string
  email: string
  is_active: boolean
  must_change_password: boolean
  created_at?: string | null
}

export const BLINDNESS_OPTIONS: { value: BlindnessType; label: string }[] = [
  { value: 'none', label: 'None' },
  { value: 'totally_blind', label: 'Totally blind (full voice assistance)' },
  { value: 'low_vision', label: 'Low vision (scaling & high contrast)' },
  { value: 'colorblind_protanopia', label: 'Colorblind — Protanopia (red-weak)' },
  { value: 'colorblind_deuteranopia', label: 'Colorblind — Deuteranopia (green-weak)' },
  { value: 'colorblind_tritanopia', label: 'Colorblind — Tritanopia (blue-weak)' },
  { value: 'achromatopsia', label: 'Achromatopsia (no color vision)' },
  { value: 'low_vision_and_colorblind', label: 'Low vision and colorblind' },
]

export const CONTRAST_OPTIONS: { value: ContrastTheme; label: string }[] = [
  { value: 'standard', label: 'Standard light' },
  { value: 'high_contrast_dark', label: 'High-contrast dark' },
  { value: 'yellow_on_black', label: 'Yellow on black' },
  { value: 'black_on_cream', label: 'Black on cream' },
]

export const DEFAULT_ACCESSIBILITY: AccessibilityPreferencesInput = {
  blindness_type: 'none',
  accessibility_notes: null,
  voice_assistant_enabled: false,
  screen_reader_mode: false,
  typing_char_echo: true,
  speech_rate: 1.0,
  speech_pitch: 1.0,
  preferred_voice: null,
  auto_describe_images: true,
  auto_read_math: true,
  font_scale: 1.0,
  line_height: 1.5,
  letter_spacing: 0.0,
  contrast_theme: 'standard',
  dyslexia_friendly_font: false,
  avoid_color_diagrams: false,
}
