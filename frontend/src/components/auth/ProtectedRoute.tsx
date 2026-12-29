import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../../providers/AuthProvider'
import type { UserRole } from '../../types/auth'

interface ProtectedRouteProps {
  children: ReactNode
  allowedRoles?: UserRole[]
  allowMustChangePassword?: boolean
}

export function ProtectedRoute({
  children,
  allowedRoles,
  allowMustChangePassword = false,
}: ProtectedRouteProps) {
  const { session, userDetails, loading } = useAuth()
  const location = useLocation()

  if (loading) {
    return (
      <div
        role="status"
        aria-live="polite"
        className="mx-auto max-w-2xl px-6 py-16 text-center text-slate-700"
      >
        Verifying your session…
      </div>
    )
  }

  if (!session || !userDetails) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />
  }

  if (userDetails.profile.must_change_password && !allowMustChangePassword) {
    return <Navigate to="/change-password" replace />
  }

  if (allowedRoles && !allowedRoles.includes(userDetails.profile.role)) {
    return <Navigate to="/unauthorized" replace />
  }

  return <>{children}</>
}
