import { apiClient } from './client'
import { API_CONFIG } from './config'
import type {
  GenerateImageDescriptionResponse,
  ImageReviewItem,
  ReviewImagePayload,
  StudentVerifiedImageItem,
} from '../types/vision'

function authHeaders(accessToken: string): HeadersInit {
  return { Authorization: `Bearer ${accessToken}` }
}

export function fetchExamImagesForReview(
  accessToken: string,
  examId: string,
  signal?: AbortSignal,
): Promise<ImageReviewItem[]> {
  return apiClient.get<ImageReviewItem[]>(
    `${API_CONFIG.v1Prefix}/faculty/exams/${examId}/images`,
    { headers: authHeaders(accessToken), signal },
  )
}

export function generateImageAiDescription(
  accessToken: string,
  imageId: string,
  regenerate = false,
): Promise<GenerateImageDescriptionResponse> {
  const qs = regenerate ? '?regenerate=true' : ''
  return apiClient.post<GenerateImageDescriptionResponse>(
    `${API_CONFIG.v1Prefix}/faculty/exams/images/${imageId}/interpret${qs}`,
    undefined,
    { headers: authHeaders(accessToken), timeoutMs: 90000 },
  )
}

export function submitImageReview(
  accessToken: string,
  imageId: string,
  payload: ReviewImagePayload,
): Promise<ImageReviewItem> {
  return apiClient.patch<ImageReviewItem>(
    `${API_CONFIG.v1Prefix}/faculty/exams/images/${imageId}/review`,
    payload,
    { headers: authHeaders(accessToken) },
  )
}

export function fetchStudentVerifiedImages(
  accessToken: string,
  examId: string,
  signal?: AbortSignal,
): Promise<StudentVerifiedImageItem[]> {
  return apiClient.get<StudentVerifiedImageItem[]>(
    `${API_CONFIG.v1Prefix}/student/exams/${examId}/images`,
    { headers: authHeaders(accessToken), signal },
  )
}
