import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { getDashboardPathForRole, useAuth } from '../providers/AuthProvider'

export function LoginPage() {
  const { signIn, userDetails, loading, authError, clearError } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const stateMessage = (location.state as { message?: string } | null)?.message

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [emailError, setEmailError] = useState<string | null>(null)
  const [passwordError, setPasswordError] = useState<string | null>(null)

  if (!loading && userDetails) {
    if (userDetails.profile.must_change_password) {
      return <Navigate to="/change-password" replace />
    }
    return (
      <Navigate to={getDashboardPathForRole(userDetails.profile.role)} replace />
    )
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    clearError()
    setError(null)

    const trimmedEmail = email.trim()
    let valid = true

    if (!trimmedEmail || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(trimmedEmail)) {
      setEmailError('Enter a valid email address.')
      valid = false
    } else {
      setEmailError(null)
    }

    if (!password) {
      setPasswordError('Enter your password.')
      valid = false
    } else {
      setPasswordError(null)
    }

    if (!valid) return

    setSubmitting(true)
    try {
      const details = await signIn(trimmedEmail, password)
      if (details.profile.must_change_password) {
        navigate('/change-password', { replace: true })
        return
      }
      navigate(getDashboardPathForRole(details.profile.role), { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to sign in.')
    } finally {
      setSubmitting(false)
    }
  }

  const displayedError = error ?? authError

  return (
    <div className="mx-auto max-w-md px-6 py-12">
      <div className="rounded-md border border-slate-200 bg-white p-8">
        <h1 className="text-2xl font-bold text-slate-900">Sign in to Examora</h1>
        <p className="mt-2 text-sm text-slate-700">
          Use your registered email and password. Visually impaired students who
          received credentials from faculty can sign in directly below.
        </p>

        {stateMessage && (
          <div
            role="status"
            aria-live="polite"
            className="mt-4 rounded border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-slate-900"
          >
            <strong className="font-semibold">Success:</strong> {stateMessage}
          </div>
        )}

        {displayedError && (
          <div
            role="alert"
            className="mt-4 rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900"
          >
            <strong className="font-semibold">Sign-in error:</strong>{' '}
            {displayedError}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} noValidate className="mt-6 space-y-5">
          <div>
            <label
              htmlFor="login-email"
              className="block text-sm font-medium text-slate-900"
            >
              Email address
            </label>
            <input
              id="login-email"
              name="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              aria-invalid={Boolean(emailError)}
              aria-describedby={emailError ? 'login-email-error' : undefined}
              className="mt-1.5 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-slate-900"
            />
            {emailError && (
              <p id="login-email-error" className="mt-1 text-sm text-amber-800">
                {emailError}
              </p>
            )}
          </div>

          <div>
            <div className="flex items-center justify-between">
              <label
                htmlFor="login-password"
                className="block text-sm font-medium text-slate-900"
              >
                Password
              </label>
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-pressed={showPassword}
                className="text-sm font-medium text-blue-800 underline underline-offset-2 hover:text-blue-950"
              >
                {showPassword ? 'Hide password' : 'Show password'}
              </button>
            </div>
            <input
              id="login-password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              aria-invalid={Boolean(passwordError)}
              aria-describedby={passwordError ? 'login-password-error' : undefined}
              className="mt-1.5 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-slate-900"
            />
            {passwordError && (
              <p id="login-password-error" className="mt-1 text-sm text-amber-800">
                {passwordError}
              </p>
            )}
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? 'Signing in…' : 'Sign in'}
          </button>
        </form>

        <p className="mt-6 text-sm text-slate-700">
          Need an account?{' '}
          <Link
            to="/register"
            className="font-medium text-blue-800 underline underline-offset-2 hover:text-blue-950"
          >
            Create a faculty or student account
          </Link>
        </p>
      </div>
    </div>
  )
}
