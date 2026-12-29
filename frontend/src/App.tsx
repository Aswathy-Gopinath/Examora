import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { ProtectedRoute } from './components/auth/ProtectedRoute'
import { AppLayout } from './components/layout/AppLayout'
import { AccessibilitySettingsPage } from './pages/AccessibilitySettingsPage'
import { AdminDashboardPage } from './pages/AdminDashboardPage'
import { ChangePasswordPage } from './pages/ChangePasswordPage'
import { FacultyAccessibilityPage } from './pages/FacultyAccessibilityPage'
import { FacultyDashboardPage } from './pages/FacultyDashboardPage'
import { FacultyExamEditorPage } from './pages/FacultyExamEditorPage'
import { FacultyExamPreviewPage } from './pages/FacultyExamPreviewPage'
import { FacultyExamsPage } from './pages/FacultyExamsPage'
import { FacultyExtractionReviewPage } from './pages/FacultyExtractionReviewPage'
import { FacultyImageReviewPage } from './pages/FacultyImageReviewPage'
import { FacultyProfilePage } from './pages/FacultyProfilePage'
import { FacultyStudentsPage } from './pages/FacultyStudentsPage'
import { HomePage } from './pages/HomePage'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'
import { StudentDashboardPage } from './pages/StudentDashboardPage'
import { StudentProfilePage } from './pages/StudentProfilePage'
import { UnauthorizedPage } from './pages/UnauthorizedPage'
import { AccessibilityProvider } from './providers/AccessibilityProvider'
import { AuthProvider } from './providers/AuthProvider'

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AccessibilityProvider>
          <AppLayout>
            <Routes>
              <Route path="/" element={<HomePage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route path="/unauthorized" element={<UnauthorizedPage />} />
              <Route
                path="/change-password"
                element={
                  <ProtectedRoute allowMustChangePassword>
                    <ChangePasswordPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/student"
                element={
                  <ProtectedRoute allowedRoles={['student']}>
                    <StudentDashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/student/profile"
                element={
                  <ProtectedRoute allowedRoles={['student']}>
                    <StudentProfilePage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/student/accessibility"
                element={
                  <ProtectedRoute allowedRoles={['student']}>
                    <AccessibilitySettingsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/faculty"
                element={
                  <ProtectedRoute allowedRoles={['faculty']}>
                    <FacultyDashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/faculty/exams"
                element={
                  <ProtectedRoute allowedRoles={['faculty']}>
                    <FacultyExamsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/faculty/exams/:examId"
                element={
                  <ProtectedRoute allowedRoles={['faculty']}>
                    <FacultyExamEditorPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/faculty/exams/:examId/preview"
                element={
                  <ProtectedRoute allowedRoles={['faculty']}>
                    <FacultyExamPreviewPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/faculty/exams/:examId/images"
                element={
                  <ProtectedRoute allowedRoles={['faculty']}>
                    <FacultyImageReviewPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/faculty/exams/:examId/accessibility"
                element={
                  <ProtectedRoute allowedRoles={['faculty']}>
                    <FacultyAccessibilityPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/faculty/exams/:examId/files/:fileId/review"
                element={
                  <ProtectedRoute allowedRoles={['faculty']}>
                    <FacultyExtractionReviewPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/faculty/students"
                element={
                  <ProtectedRoute allowedRoles={['faculty']}>
                    <FacultyStudentsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/faculty/profile"
                element={
                  <ProtectedRoute allowedRoles={['faculty']}>
                    <FacultyProfilePage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin"
                element={
                  <ProtectedRoute allowedRoles={['admin']}>
                    <AdminDashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </AppLayout>
        </AccessibilityProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}

export default App
