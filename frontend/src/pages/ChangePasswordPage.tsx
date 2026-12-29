import { useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { ApiError, changeOwnPassword } from '../api'
import { getDashboardPathForRole, useAuth } from '../providers/AuthProvider'

export function ChangePasswordPage() {
  const { session, userDetails, refreshProfile } = useAuth()
  const navigate = useNavigate()
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)

    if (
      newPassword.length < 8 ||
      !/[A-Za-z]/.test(newPassword) ||
      !/\d/.test(newPassword)
    ) {
      setError('Password must be at least 8 characters and include a letter and a number.')
      return
    }
    if (newPassword !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }
    if (!session) {
      setError('Your session has expired. Please sign in again.')
      return
    }

    setSubmitting(true)
    try {
      await changeOwnPassword(session.access_token, newPassword)
      const updated = await refreshProfile()
      const role = updated?.profile.role ?? userDetails?.profile.role ?? 'student'
      navigate(getDashboardPathForRole(role), { replace: true })
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Unable to update your password. Please try again.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-md px-6 py-12">
      <div className="rounded-md border border-slate-200 bg-white p-8">
        <h1 className="text-2xl font-bold text-slate-900">
          Set a new password
        </h1>
        <p className="mt-2 text-sm text-slate-700">
          {userDetails?.profile.must_change_password
            ? 'Your account was created with a temporary password. Please choose a new password before continuing.'
            : 'Update your account password below.'}
        </p>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900"
          >
            {error}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} noValidate className="mt-6 space-y-5">
          <div>
            <label htmlFor="new-password" className="block text-sm font-medium text-slate-900">
              New password
            </label>
            <input
              id="new-password"
              type="password"
              autoComplete="new-password"
              required
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
            />
          </div>
          <div>
            <label htmlFor="confirm-new-password" className="block text-sm font-medium text-slate-900">
              Confirm new password
            </label>
            <input
              id="confirm-new-password"
              type="password"
              autoComplete="new-password"
              required
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
            />
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? 'Updating…' : 'Save new password'}
          </button>
        </form>
      </div>
    </div>
  )
}
