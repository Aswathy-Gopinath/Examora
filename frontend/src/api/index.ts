export { ApiError, apiClient, apiRequest } from './client'
export type { ApiErrorCode, RequestOptions } from './client'
export { API_CONFIG, buildApiUrl, getApiBaseUrl } from './config'
export { getBackendHealth } from './health'
export type { HealthResponse } from './health'
export {
  changeOwnPassword,
  createFacultyCourse,
  createFacultySubject,
  fetchAdminUsers,
  fetchCurrentUser,
  fetchFacultyCourses,
  fetchFacultySubjects,
  fetchManagedStudentDetail,
  fetchManagedStudents,
  provisionStudentAccount,
  registerAccount,
  resetManagedStudentPassword,
  toggleManagedStudentActive,
  updateManagedStudent,
} from './auth'
export {
  addExamQuestion,
  addQuestionEquation,
  archiveFacultyExam,
  createFacultyExam,
  deleteDraftExam,
  deleteExamQuestion,
  deleteQuestionEquation,
  deleteQuestionImage,
  deleteSourcePaperFile,
  fetchFacultyExamDetail,
  fetchFacultyExams,
  markFacultyExamDraft,
  reorderExamQuestions,
  updateExamQuestion,
  updateFacultyExam,
  updateQuestionImage,
  uploadQuestionImageFile,
  uploadSourcePaperFile,
} from './exams'
export { commitExtractedQuestions, runFileExtraction } from './ingestion'
export {
  fetchAccessibilityHistory,
  fetchLatestAccessibilityReport,
  publishExam,
  runAccessibilityAnalysis,
} from './accessibility'
export {
  fetchExamImagesForReview,
  fetchStudentVerifiedImages,
  generateImageAiDescription,
  submitImageReview,
} from './vision'
export {
  fetchFacultyDashboard,
  fetchStudentDashboard,
  updateFacultyProfile,
  updateStudentAccessibility,
  updateStudentProfile,
} from './dashboard'
