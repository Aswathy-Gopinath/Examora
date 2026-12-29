import { apiClient } from './client'
import { API_CONFIG } from './config'
import type {
  AccessibilityReportHistoryItem,
  AccessibilityReportResponse,
  PublishExamResponse,
} from '../types/accessibility'

function authHeaders(accessToken: string): HeadersInit {
  return { Authorization: `Bearer ${accessToken}` }
}

const BASE = `${API_CONFIG.v1Prefix}/faculty/exams`

export function runAccessibilityAnalysis(
  accessToken: string,
  examId: string,
): Promise<AccessibilityReportResponse> {
  return apiClient.post<AccessibilityReportResponse>(
    `${BASE}/${examId}/accessibility/analyze`,
    undefined,
    { headers: authHeaders(accessToken), timeoutMs: 60000 },
  )
}

export function fetchLatestAccessibilityReport(
  accessToken: string,
  examId: string,
  signal?: AbortSignal,
): Promise<AccessibilityReportResponse | null> {
  return apiClient.get<AccessibilityReportResponse | null>(
    `${BASE}/${examId}/accessibility/latest`,
    { headers: authHeaders(accessToken), signal },
  )
}

export function fetchAccessibilityHistory(
  accessToken: string,
  examId: string,
  signal?: AbortSignal,
): Promise<AccessibilityReportHistoryItem[]> {
  return apiClient.get<AccessibilityReportHistoryItem[]>(
    `${BASE}/${examId}/accessibility/history`,
    { headers: authHeaders(accessToken), signal },
  )
}

export function publishExam(
  accessToken: string,
  examId: string,
): Promise<PublishExamResponse> {
  return apiClient.post<PublishExamResponse>(
    `${BASE}/${examId}/publish`,
    undefined,
    { headers: authHeaders(accessToken), timeoutMs: 60000 },
  )
}
