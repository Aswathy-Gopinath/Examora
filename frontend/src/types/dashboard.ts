import type { AccessibilityPreferencesInput } from './auth'

export interface UpdateStudentProfilePayload {
  full_name: string
  phone?: string | null
}

export interface UpdateFacultyProfilePayload {
  full_name: string
  phone?: string | null
  employee_id?: string | null
  department?: string | null
  designation?: string | null
  institution?: string | null
  bio?: string | null
}

export interface StudentAcademicSummary {
  roll_number: string | null
  course_name: string | null
  course_code: string | null
  semester: string | null
  section: string | null
  extended_time_multiplier: number
  subjects: string[]
}

export interface StudentExamItem {
  id: string
  title: string
  subject_name: string | null
  exam_type: string
  duration_minutes: number
  total_marks: number
  scheduled_start: string | null
  scheduled_end: string | null
  attempt_status: string | null
  submitted_at: string | null
}

export interface StudentPublishedResultItem {
  attempt_id: string
  exam_id: string
  exam_title: string
  mcq_score: number
  descriptive_score: number
  total_score: number
  max_score: number
  overall_feedback: string | null
  published_at: string | null
}

export interface StudentDashboardSummary {
  assigned_count: number
  upcoming_count: number
  available_count: number
  completed_count: number
  published_results_count: number
}

export interface StudentDashboardResponse {
  academic: StudentAcademicSummary
  summary: StudentDashboardSummary
  upcoming_exams: StudentExamItem[]
  available_exams: StudentExamItem[]
  completed_exams: StudentExamItem[]
  published_results: StudentPublishedResultItem[]
}

export interface FacultyDashboardStats {
  total_students_managed: number
  total_exams_created: number
  draft_exams: number
  scheduled_exams: number
  published_exams: number
  upcoming_exams: number
  total_submissions: number
}

export interface FacultyExamItem {
  id: string
  title: string
  subject_name: string | null
  exam_type: string
  status: string
  duration_minutes: number
  total_marks: number
  scheduled_start: string | null
  scheduled_end: string | null
  latest_accessibility_score: number | null
}

export interface FacultySubmissionItem {
  attempt_id: string
  exam_id: string
  exam_title: string
  student_id: string
  student_name: string
  roll_number: string | null
  status: string
  submitted_at: string | null
  result_status: string | null
}

export interface FacultyDashboardResponse {
  stats: FacultyDashboardStats
  upcoming_exams: FacultyExamItem[]
  recent_submissions: FacultySubmissionItem[]
}

export type AccessibilityPreferencesPayload = AccessibilityPreferencesInput
