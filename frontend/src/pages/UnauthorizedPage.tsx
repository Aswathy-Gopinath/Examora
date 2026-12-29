import { Link } from 'react-router-dom'
import { getDashboardPathForRole, useAuth } from '../providers/AuthProvider'

export function UnauthorizedPage() {
  const { userDetails } = useAuth()

  return (
    <div className="mx-auto max-w-lg px-6 py-16">
      <div className="rounded-md border border-slate-200 bg-white p-8">
        <h1 className="text-2xl font-bold text-slate-900">Access denied</h1>
        <p className="mt-3 text-sm text-slate-700">
          Your account does not have permission to view this page.
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          {userDetails ? (
            <Link
              to={getDashboardPathForRole(userDetails.profile.role)}
              className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
            >
              Return to dashboard
            </Link>
          ) : (
            <Link
              to="/login"
              className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
            >
              Sign in
            </Link>
          )}
          <Link
            to="/"
            className="rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100"
          >
            Go home
          </Link>
        </div>
      </div>
    </div>
  )
}
