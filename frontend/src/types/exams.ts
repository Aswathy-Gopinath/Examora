export type ExamType = 'mcq' | 'descriptive' | 'mixed'
export type CreationSource = 'manual' | 'file_upload'
export type ResultsReleaseMode = 'instant_mcq' | 'manual_publish'
export type QuestionType = 'mcq' | 'descriptive'
export type OptionLabel = 'A' | 'B' | 'C' | 'D' | 'E' | 'F'

export interface CreateExamPayload {
  title: string
  subject_id: string
  description?: string | null
  instructions?: string | null
  exam_type: ExamType
  creation_source: CreationSource
  duration_minutes: number
  total_marks: number
  publish_threshold: number
  results_release_mode: ResultsReleaseMode
  scheduled_start?: string | null
  scheduled_end?: string | null
  course_ids?: string[]
  student_ids?: string[]
}

export interface UpdateExamPayload {
  title?: string
  subject_id?: string
  description?: string | null
  instructions?: string | null
  exam_type?: ExamType
  creation_source?: CreationSource
  duration_minutes?: number
  total_marks?: number
  publish_threshold?: number
  results_release_mode?: ResultsReleaseMode
  scheduled_start?: string | null
  scheduled_end?: string | null
  course_ids?: string[]
  student_ids?: string[]
}

export interface QuestionOptionInput {
  label: OptionLabel
  option_text: string
  latex_source?: string | null
  is_correct: boolean
}

export interface QuestionInput {
  question_type: QuestionType
  stem_text: string
  marks: number
  options: QuestionOptionInput[]
  explanation?: string | null
  grading_rubric?: string | null
}

export interface ExamFileItem {
  id: string
  exam_id: string
  original_filename: string
  file_type: string
  mime_type?: string | null
  file_size_bytes?: number | null
  storage_path: string
  processing_status: string
  signed_url?: string | null
  created_at?: string | null
}

export interface QuestionOptionItem {
  id: string
  label: string
  option_text: string
  latex_source?: string | null
  order_index: number
  is_correct: boolean
}

export interface QuestionImageItem {
  id: string
  storage_path: string
  alt_text_short?: string | null
  description_detailed?: string | null
  description_source: string
  verification_status: string
  color_safety_status: string
  order_index: number
  signed_url?: string | null
}

export interface QuestionEquationItem {
  id: string
  position_token: string
  latex_source: string
  mathml?: string | null
  speech_text?: string | null
  speech_override: boolean
  verification_status: string
  order_index: number
}

export interface QuestionItem {
  id: string
  exam_id: string
  order_index: number
  question_type: QuestionType
  stem_text: string
  stem_source: string
  marks: number
  explanation?: string | null
  grading_rubric?: string | null
  options: QuestionOptionItem[]
  images: QuestionImageItem[]
  equations: QuestionEquationItem[]
}

export interface ExamListItem {
  id: string
  title: string
  subject_id: string
  subject_name?: string | null
  exam_type: ExamType
  creation_source: CreationSource
  status: string
  duration_minutes: number
  total_marks: number
  publish_threshold: number
  latest_accessibility_score?: number | null
  critical_issue_count: number
  results_release_mode: ResultsReleaseMode
  scheduled_start?: string | null
  scheduled_end?: string | null
  question_count: number
  file_count: number
  created_at?: string | null
  updated_at?: string | null
}

export interface ExamDetailResponse {
  id: string
  title: string
  subject_id: string
  subject_name?: string | null
  description?: string | null
  instructions?: string | null
  exam_type: ExamType
  creation_source: CreationSource
  status: string
  duration_minutes: number
  total_marks: number
  computed_marks_sum: number
  publish_threshold: number
  latest_accessibility_score?: number | null
  critical_issue_count: number
  results_release_mode: ResultsReleaseMode
  scheduled_start?: string | null
  scheduled_end?: string | null
  published_at?: string | null
  course_ids: string[]
  student_ids: string[]
  files: ExamFileItem[]
  questions: QuestionItem[]
  created_at?: string | null
  updated_at?: string | null
}
