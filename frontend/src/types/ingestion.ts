export type OptionLabel = 'A' | 'B' | 'C' | 'D' | 'E' | 'F'
export type StemSource = 'pdf_text' | 'docx_text' | 'ocr'
export type EquationSource = 'docx_omml' | 'ocr_draft' | 'manual'

export interface ExtractedEquationDraft {
  position_token: string
  latex_source: string
  source_type: EquationSource
}

export interface ExtractedOptionDraft {
  label: OptionLabel
  option_text: string
  is_correct?: boolean
}

export interface ExtractedImageDraft {
  temp_id: string
  filename: string
  storage_path: string | null
  signed_url: string | null
  page_number: number
  width: number | null
  height: number | null
  question_number_hint: number | null
  source_location: string | null
  alt_text_short: string | null
}

export interface ExtractedTableDraft {
  page_number: number
  rows: string[][]
  question_number_hint: number | null
}

export interface ExtractedPageSummary {
  page_number: number
  char_count: number
  is_scanned: boolean
  ocr_used: boolean
  ocr_confidence: number | null
  image_count: number
  table_count: number
  warning: string | null
}

export interface ExtractedQuestionDraft {
  temp_id: string
  question_number: number
  question_type: 'mcq' | 'descriptive'
  stem_text: string
  stem_source: StemSource
  page_number: number
  source_location: string | null
  marks: number
  ocr_confidence: number | null
  heading: string | null
  options: ExtractedOptionDraft[]
  equations: ExtractedEquationDraft[]
  image_temp_ids: string[]
  warnings: string[]
}

export interface ExtractionPreviewResponse {
  file_id: string
  exam_id: string
  original_filename: string
  file_type: string
  processing_status: string
  ocr_available: boolean
  libreoffice_available: boolean
  ocr_used: boolean
  avg_ocr_confidence: number | null
  page_count: number
  headings: string[]
  pages: ExtractedPageSummary[]
  tables: ExtractedTableDraft[]
  images: ExtractedImageDraft[]
  questions: ExtractedQuestionDraft[]
  warnings: string[]
  raw_text_preview: string
}

export interface CommitExtractionPayload {
  questions: {
    question_type: 'mcq' | 'descriptive'
    stem_text: string
    stem_source: StemSource
    marks: number
    ocr_confidence: number | null
    options: { label: OptionLabel; option_text: string; is_correct: boolean }[]
    equations: { position_token: string; latex_source: string; source_type: EquationSource }[]
    staging_image_paths: string[]
  }[]
  replace_existing_extracted: boolean
}

export interface CommitExtractionResponse {
  exam_id: string
  file_id: string
  inserted_questions: number
  skipped_duplicates: number
  attached_images: number
  attached_equations: number
  message: string
}
