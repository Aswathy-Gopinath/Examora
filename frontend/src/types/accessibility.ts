export type IssueSeverity = 'critical' | 'high' | 'medium' | 'low'

export type IssueCategory =
  | 'document_structure'
  | 'text_readability'
  | 'images_and_diagrams'
  | 'tables'
  | 'mathematical_expressions'
  | 'colour_accessibility'
  | 'navigation_and_interaction'

export interface AccessibilityIssueItem {
  id?: string | null
  title: string
  description: string
  category: IssueCategory
  severity: IssueSeverity
  db_severity: 'critical' | 'warning' | 'info'
  affected_groups: string[]
  question_id?: string | null
  question_number?: number | null
  page_number?: number | null
  target_type: 'exam' | 'question' | 'option' | 'image' | 'equation' | 'file'
  target_id?: string | null
  recommendation: string
  requires_manual_verification: boolean
  wcag_reference?: string | null
  points_impact: number
  is_resolved: boolean
}

export interface CategoryScoreItem {
  category: IssueCategory
  label: string
  weight: number
  score: number
  issue_count: number
  critical_count: number
}

export interface StudentReadinessItem {
  student_id: string
  full_name: string
  roll_number?: string | null
  blindness_type: string
  readiness_score: number
  blocking_issues_count: number
  notes: string[]
}

export interface NotEvaluatedCheck {
  check_name: string
  category: IssueCategory
  reason: string
  manual_action: string
}

export interface AccessibilityReportResponse {
  report_id: string
  exam_id: string
  exam_title: string
  overall_score: number
  publish_threshold: number
  critical_issue_count: number
  publish_eligible: boolean
  is_wcag_certified: boolean
  disclaimer: string
  validation_status: 'eligible_to_publish' | 'needs_fixes' | 'blocked_critical'
  categories: CategoryScoreItem[]
  issues: AccessibilityIssueItem[]
  student_readiness: StudentReadinessItem[]
  not_evaluated_checks: NotEvaluatedCheck[]
  created_at?: string | null
}

export interface AccessibilityReportHistoryItem {
  report_id: string
  overall_score: number
  threshold_applied: number
  critical_issue_count: number
  publish_eligible: boolean
  created_at?: string | null
}

export interface PublishExamResponse {
  exam_id: string
  status: string
  overall_score: number
  publish_threshold: number
  published_at?: string | null
  message: string
}
