import { apiClient } from './client'
import { API_CONFIG } from './config'
import type {
  AdminUserItem,
  CourseItem,
  CurrentUserResponse,
  FacultyCreateStudentPayload,
  ManagedStudentItem,
  ProvisionedStudentResponse,
  RegisterPayload,
  RegisterResponse,
  ResetPasswordResponse,
  StudentDetailResponse,
  StudentFilterParams,
  SubjectItem,
  UpdateManagedStudentPayload,
} from '../types/auth'

function authHeaders(accessToken: string): HeadersInit {
  return { Authorization: `Bearer ${accessToken}` }
}

export function registerAccount(payload: RegisterPayload): Promise<RegisterResponse> {
  return apiClient.post<RegisterResponse>(`${API_CONFIG.v1Prefix}/auth/register`, payload)
}

export function fetchCurrentUser(
  accessToken: string,
  signal?: AbortSignal,
): Promise<CurrentUserResponse> {
  return apiClient.get<CurrentUserResponse>(`${API_CONFIG.v1Prefix}/auth/me`, {
    headers: authHeaders(accessToken),
    signal,
  })
}

export function changeOwnPassword(
  accessToken: string,
  newPassword: string,
): Promise<{ message: string }> {
  return apiClient.post<{ message: string }>(
    `${API_CONFIG.v1Prefix}/auth/change-password`,
    { new_password: newPassword },
    { headers: authHeaders(accessToken) },
  )
}

export function fetchFacultyCourses(
  accessToken: string,
  signal?: AbortSignal,
): Promise<CourseItem[]> {
  return apiClient.get<CourseItem[]>(`${API_CONFIG.v1Prefix}/faculty/courses`, {
    headers: authHeaders(accessToken),
    signal,
  })
}

export function createFacultyCourse(
  accessToken: string,
  payload: { code: string; name: string; academic_year?: string | null; description?: string | null },
): Promise<CourseItem> {
  return apiClient.post<CourseItem>(
    `${API_CONFIG.v1Prefix}/faculty/courses`,
    payload,
    { headers: authHeaders(accessToken) },
  )
}

export function fetchFacultySubjects(
  accessToken: string,
  signal?: AbortSignal,
): Promise<SubjectItem[]> {
  return apiClient.get<SubjectItem[]>(`${API_CONFIG.v1Prefix}/faculty/subjects`, {
    headers: authHeaders(accessToken),
    signal,
  })
}

export function createFacultySubject(
  accessToken: string,
  payload: { code: string; name: string; course_id?: string | null; description?: string | null },
): Promise<SubjectItem> {
  return apiClient.post<SubjectItem>(
    `${API_CONFIG.v1Prefix}/faculty/subjects`,
    payload,
    { headers: authHeaders(accessToken) },
  )
}

export function fetchManagedStudents(
  accessToken: string,
  filters?: StudentFilterParams,
  signal?: AbortSignal,
): Promise<ManagedStudentItem[]> {
  const params = new URLSearchParams()
  if (filters?.search?.trim()) params.set('search', filters.search.trim())
  if (filters?.course_id) params.set('course_id', filters.course_id)
  if (filters?.semester?.trim()) params.set('semester', filters.semester.trim())
  if (filters?.section?.trim()) params.set('section', filters.section.trim())
  if (filters?.is_active !== undefined) params.set('is_active', String(filters.is_active))
  const qs = params.toString()
  const path = `${API_CONFIG.v1Prefix}/faculty/students${qs ? `?${qs}` : ''}`
  return apiClient.get<ManagedStudentItem[]>(path, {
    headers: authHeaders(accessToken),
    signal,
  })
}

export function fetchManagedStudentDetail(
  accessToken: string,
  studentId: string,
  signal?: AbortSignal,
): Promise<StudentDetailResponse> {
  return apiClient.get<StudentDetailResponse>(
    `${API_CONFIG.v1Prefix}/faculty/students/${studentId}`,
    { headers: authHeaders(accessToken), signal },
  )
}

export function updateManagedStudent(
  accessToken: string,
  studentId: string,
  payload: UpdateManagedStudentPayload,
): Promise<StudentDetailResponse> {
  return apiClient.patch<StudentDetailResponse>(
    `${API_CONFIG.v1Prefix}/faculty/students/${studentId}`,
    payload,
    { headers: authHeaders(accessToken) },
  )
}

export function provisionStudentAccount(
  accessToken: string,
  payload: FacultyCreateStudentPayload,
): Promise<ProvisionedStudentResponse> {
  return apiClient.post<ProvisionedStudentResponse>(
    `${API_CONFIG.v1Prefix}/faculty/students`,
    payload,
    { headers: authHeaders(accessToken) },
  )
}

export function resetManagedStudentPassword(
  accessToken: string,
  studentId: string,
): Promise<ResetPasswordResponse> {
  return apiClient.post<ResetPasswordResponse>(
    `${API_CONFIG.v1Prefix}/faculty/students/${studentId}/reset-password`,
    undefined,
    { headers: authHeaders(accessToken) },
  )
}

export function toggleManagedStudentActive(
  accessToken: string,
  studentId: string,
): Promise<{ user_id: string; is_active: boolean }> {
  return apiClient.post<{ user_id: string; is_active: boolean }>(
    `${API_CONFIG.v1Prefix}/faculty/students/${studentId}/toggle-active`,
    undefined,
    { headers: authHeaders(accessToken) },
  )
}

export function fetchAdminUsers(
  accessToken: string,
  signal?: AbortSignal,
): Promise<AdminUserItem[]> {
  return apiClient.get<AdminUserItem[]>(`${API_CONFIG.v1Prefix}/admin/users`, {
    headers: authHeaders(accessToken),
    signal,
  })
}
