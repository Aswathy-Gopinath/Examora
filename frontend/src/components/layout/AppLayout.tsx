import type { ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { getDashboardPathForRole, useAuth } from '../../providers/AuthProvider'

export function AppLayout({ children }: { children: ReactNode }) {
  const { userDetails, signOut } = useAuth()
  const navigate = useNavigate()
  const role = userDetails?.profile.role

  const handleSignOut = async () => {
    await signOut()
    navigate('/login', { replace: true })
  }

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:rounded focus:bg-slate-900 focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-white"
      >
        Skip to main content
      </a>

      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-5xl px-6 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-6">
            <Link
              to="/"
              className="text-xl font-bold tracking-tight text-slate-900 no-underline hover:opacity-80"
            >
              Examora
            </Link>
            <nav aria-label="Primary navigation" className="flex flex-wrap items-center gap-4 text-sm">
              {!role ? (
                <>
                  <Link
                    to="/login"
                    className="font-medium text-slate-700 hover:text-slate-900 underline-offset-4 hover:underline"
                  >
                    Sign in
                  </Link>
                  <Link
                    to="/register"
                    className="rounded border border-slate-300 bg-slate-50 px-3 py-1.5 font-medium text-slate-900 hover:bg-slate-100"
                  >
                    Create account
                  </Link>
                </>
              ) : (
                <>
                  <Link
                    to={getDashboardPathForRole(role)}
                    className="font-medium text-slate-700 hover:text-slate-900 underline-offset-4 hover:underline"
                  >
                    Dashboard
                  </Link>
                  {role === 'student' && (
                    <>
                      <Link
                        to="/student/profile"
                        className="font-medium text-slate-700 hover:text-slate-900 underline-offset-4 hover:underline"
                      >
                        Profile
                      </Link>
                      <Link
                        to="/student/accessibility"
                        className="font-medium text-slate-700 hover:text-slate-900 underline-offset-4 hover:underline"
                      >
                        Accessibility
                      </Link>
                    </>
                  )}
                  {role === 'faculty' && (
                    <>
                      <Link
                        to="/faculty/exams"
                        className="font-medium text-slate-700 hover:text-slate-900 underline-offset-4 hover:underline"
                      >
                        Exams
                      </Link>
                      <Link
                        to="/faculty/students"
                        className="font-medium text-slate-700 hover:text-slate-900 underline-offset-4 hover:underline"
                      >
                        Students
                      </Link>
                      <Link
                        to="/faculty/profile"
                        className="font-medium text-slate-700 hover:text-slate-900 underline-offset-4 hover:underline"
                      >
                        Profile
                      </Link>
                    </>
                  )}
                </>
              )}
            </nav>
          </div>

          {userDetails && (
            <div className="flex items-center gap-3 text-sm">
              <span className="text-slate-700">
                <strong className="font-semibold text-slate-900">
                  {userDetails.profile.full_name}
                </strong>{' '}
                ({userDetails.profile.role})
              </span>
              <button
                type="button"
                onClick={() => void handleSignOut()}
                className="rounded border border-slate-300 bg-white px-3 py-1.5 font-medium text-slate-900 hover:bg-slate-100"
              >
                Sign out
              </button>
            </div>
          )}
        </div>
      </header>

      <main id="main-content" className="flex-1">
        {children}
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-5xl px-6 py-4 text-sm text-slate-600">
          Examora &mdash; Final-Year B.Tech Computer Science Major Project
        </div>
      </footer>
    </div>
  )
}
