import { apiClient } from './client'
import { API_CONFIG } from './config'
import type {
  CreateExamPayload,
  ExamDetailResponse,
  ExamFileItem,
  ExamListItem,
  QuestionEquationItem,
  QuestionImageItem,
  QuestionInput,
  UpdateExamPayload,
} from '../types/exams'

function authHeaders(accessToken: string): HeadersInit {
  return { Authorization: `Bearer ${accessToken}` }
}

const BASE = `${API_CONFIG.v1Prefix}/faculty/exams`

export function fetchFacultyExams(
  accessToken: string,
  signal?: AbortSignal,
): Promise<ExamListItem[]> {
  return apiClient.get<ExamListItem[]>(BASE, {
    headers: authHeaders(accessToken),
    signal,
  })
}

export function createFacultyExam(
  accessToken: string,
  payload: CreateExamPayload,
): Promise<ExamDetailResponse> {
  return apiClient.post<ExamDetailResponse>(BASE, payload, {
    headers: authHeaders(accessToken),
  })
}

export function fetchFacultyExamDetail(
  accessToken: string,
  examId: string,
  signal?: AbortSignal,
): Promise<ExamDetailResponse> {
  return apiClient.get<ExamDetailResponse>(`${BASE}/${examId}`, {
    headers: authHeaders(accessToken),
    signal,
  })
}

export function updateFacultyExam(
  accessToken: string,
  examId: string,
  payload: UpdateExamPayload,
): Promise<ExamDetailResponse> {
  return apiClient.patch<ExamDetailResponse>(`${BASE}/${examId}`, payload, {
    headers: authHeaders(accessToken),
  })
}

export function archiveFacultyExam(
  accessToken: string,
  examId: string,
): Promise<ExamDetailResponse> {
  return apiClient.post<ExamDetailResponse>(`${BASE}/${examId}/archive`, undefined, {
    headers: authHeaders(accessToken),
  })
}

export function markFacultyExamDraft(
  accessToken: string,
  examId: string,
): Promise<ExamDetailResponse> {
  return apiClient.post<ExamDetailResponse>(`${BASE}/${examId}/draft`, undefined, {
    headers: authHeaders(accessToken),
  })
}

export function deleteDraftExam(
  accessToken: string,
  examId: string,
): Promise<{ message: string }> {
  return apiClient.delete<{ message: string }>(`${BASE}/${examId}`, {
    headers: authHeaders(accessToken),
  })
}

export function uploadSourcePaperFile(
  accessToken: string,
  examId: string,
  file: File,
): Promise<ExamFileItem> {
  const formData = new FormData()
  formData.append('file', file)
  return apiClient.post<ExamFileItem>(`${BASE}/${examId}/files`, formData, {
    headers: authHeaders(accessToken),
    timeoutMs: 60000,
  })
}

export function deleteSourcePaperFile(
  accessToken: string,
  examId: string,
  fileId: string,
): Promise<{ message: string }> {
  return apiClient.delete<{ message: string }>(`${BASE}/${examId}/files/${fileId}`, {
    headers: authHeaders(accessToken),
  })
}

export function addExamQuestion(
  accessToken: string,
  examId: string,
  payload: QuestionInput,
): Promise<ExamDetailResponse> {
  return apiClient.post<ExamDetailResponse>(`${BASE}/${examId}/questions`, payload, {
    headers: authHeaders(accessToken),
  })
}

export function updateExamQuestion(
  accessToken: string,
  questionId: string,
  payload: QuestionInput,
): Promise<ExamDetailResponse> {
  return apiClient.patch<ExamDetailResponse>(`${BASE}/questions/${questionId}`, payload, {
    headers: authHeaders(accessToken),
  })
}

export function deleteExamQuestion(
  accessToken: string,
  questionId: string,
): Promise<ExamDetailResponse> {
  return apiClient.delete<ExamDetailResponse>(`${BASE}/questions/${questionId}`, {
    headers: authHeaders(accessToken),
  })
}

export function reorderExamQuestions(
  accessToken: string,
  examId: string,
  questionIds: string[],
): Promise<ExamDetailResponse> {
  return apiClient.post<ExamDetailResponse>(
    `${BASE}/${examId}/questions/reorder`,
    { question_ids: questionIds },
    { headers: authHeaders(accessToken) },
  )
}

export function uploadQuestionImageFile(
  accessToken: string,
  questionId: string,
  file: File,
  altTextShort?: string,
  descriptionDetailed?: string,
): Promise<QuestionImageItem> {
  const formData = new FormData()
  formData.append('file', file)
  if (altTextShort) formData.append('alt_text_short', altTextShort)
  if (descriptionDetailed) formData.append('description_detailed', descriptionDetailed)
  return apiClient.post<QuestionImageItem>(
    `${BASE}/questions/${questionId}/images`,
    formData,
    { headers: authHeaders(accessToken), timeoutMs: 30000 },
  )
}

export function updateQuestionImage(
  accessToken: string,
  imageId: string,
  payload: { alt_text_short?: string | null; description_detailed?: string | null; verified: boolean },
): Promise<{ message: string }> {
  return apiClient.patch<{ message: string }>(`${BASE}/images/${imageId}`, payload, {
    headers: authHeaders(accessToken),
  })
}

export function deleteQuestionImage(
  accessToken: string,
  imageId: string,
): Promise<{ message: string }> {
  return apiClient.delete<{ message: string }>(`${BASE}/images/${imageId}`, {
    headers: authHeaders(accessToken),
  })
}

export function addQuestionEquation(
  accessToken: string,
  questionId: string,
  payload: {
    position_token?: string | null
    latex_source: string
    speech_text?: string | null
    speech_override?: boolean
    verified?: boolean
  },
): Promise<QuestionEquationItem> {
  return apiClient.post<QuestionEquationItem>(
    `${BASE}/questions/${questionId}/equations`,
    payload,
    { headers: authHeaders(accessToken) },
  )
}

export function deleteQuestionEquation(
  accessToken: string,
  equationId: string,
): Promise<{ message: string }> {
  return apiClient.delete<{ message: string }>(`${BASE}/equations/${equationId}`, {
    headers: authHeaders(accessToken),
  })
}
