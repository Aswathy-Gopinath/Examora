export type ReviewAction = 'approve' | 'reject' | 'save_draft'
export type ColorSafetyChoice =
  | 'unchecked'
  | 'safe'
  | 'possible_issue'
  | 'confirmed_issue'
  | 'remediated'

export interface VisualInterpretationDraft {
  short_alt_text: string
  detailed_description: string
  labels_and_annotations: string[]
  numerical_values_and_trends: string[]
  uses_color_alone: boolean
  color_dependent_details: string
  color_remediation_suggestion: string
  uncertainty_notes: string
}

export interface ImageReviewItem {
  id: string
  question_id: string
  question_number: number
  question_stem_preview: string
  storage_path: string
  signed_url?: string | null
  alt_text_short?: string | null
  description_detailed?: string | null
  description_source: string
  verification_status: string
  color_safety_status: string
  color_safety_notes?: string | null
  reviewed_by?: string | null
  reviewed_at?: string | null
  gemini_configured: boolean
}

export interface GenerateImageDescriptionResponse {
  image: ImageReviewItem
  cached: boolean
  model_used?: string | null
  structured_draft?: VisualInterpretationDraft | null
  message: string
}

export interface ReviewImagePayload {
  action: ReviewAction
  alt_text_short?: string | null
  description_detailed?: string | null
  color_safety_status?: ColorSafetyChoice | null
  color_safety_notes?: string | null
}

export interface StudentVerifiedImageItem {
  id: string
  question_id: string
  signed_url?: string | null
  is_verified: boolean
  alt_text_short?: string | null
  description_detailed?: string | null
  spoken_narration: string
  color_safety_status: string
}
