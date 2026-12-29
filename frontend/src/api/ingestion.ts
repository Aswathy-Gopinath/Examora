import { apiClient } from './client'
import { API_CONFIG } from './config'
import type {
  CommitExtractionPayload,
  CommitExtractionResponse,
  ExtractionPreviewResponse,
} from '../types/ingestion'

function authHeaders(accessToken: string): HeadersInit {
  return { Authorization: `Bearer ${accessToken}` }
}

const BASE = `${API_CONFIG.v1Prefix}/faculty/exams`

export function runFileExtraction(
  accessToken: string,
  examId: string,
  fileId: string,
): Promise<ExtractionPreviewResponse> {
  return apiClient.post<ExtractionPreviewResponse>(
    `${BASE}/${examId}/files/${fileId}/extract`,
    undefined,
    { headers: authHeaders(accessToken), timeoutMs: 120000 },
  )
}

export function commitExtractedQuestions(
  accessToken: string,
  examId: string,
  fileId: string,
  payload: CommitExtractionPayload,
): Promise<CommitExtractionResponse> {
  return apiClient.post<CommitExtractionResponse>(
    `${BASE}/${examId}/files/${fileId}/commit`,
    payload,
    { headers: authHeaders(accessToken), timeoutMs: 60000 },
  )
}
