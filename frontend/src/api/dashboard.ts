import { apiClient } from './client'
import { API_CONFIG } from './config'
import type {
  AccessibilityPreferencesPayload,
  FacultyDashboardResponse,
  StudentDashboardResponse,
  UpdateFacultyProfilePayload,
  UpdateStudentProfilePayload,
} from '../types/dashboard'

function authHeaders(accessToken: string): HeadersInit {
  return { Authorization: `Bearer ${accessToken}` }
}

export function fetchStudentDashboard(
  accessToken: string,
  signal?: AbortSignal,
): Promise<StudentDashboardResponse> {
  return apiClient.get<StudentDashboardResponse>(
    `${API_CONFIG.v1Prefix}/student/dashboard`,
    { headers: authHeaders(accessToken), signal },
  )
}

export function updateStudentProfile(
  accessToken: string,
  payload: UpdateStudentProfilePayload,
): Promise<{ message: string }> {
  return apiClient.patch<{ message: string }>(
    `${API_CONFIG.v1Prefix}/student/profile`,
    payload,
    { headers: authHeaders(accessToken) },
  )
}

export function updateStudentAccessibility(
  accessToken: string,
  payload: AccessibilityPreferencesPayload,
): Promise<{ message: string; accessibility_profile: AccessibilityPreferencesPayload }> {
  return apiClient.put<{
    message: string
    accessibility_profile: AccessibilityPreferencesPayload
  }>(`${API_CONFIG.v1Prefix}/student/accessibility`, payload, {
    headers: authHeaders(accessToken),
  })
}

export function fetchFacultyDashboard(
  accessToken: string,
  signal?: AbortSignal,
): Promise<FacultyDashboardResponse> {
  return apiClient.get<FacultyDashboardResponse>(
    `${API_CONFIG.v1Prefix}/faculty/dashboard`,
    { headers: authHeaders(accessToken), signal },
  )
}

export function updateFacultyProfile(
  accessToken: string,
  payload: UpdateFacultyProfilePayload,
): Promise<{ message: string }> {
  return apiClient.patch<{ message: string }>(
    `${API_CONFIG.v1Prefix}/faculty/profile`,
    payload,
    { headers: authHeaders(accessToken) },
  )
}
