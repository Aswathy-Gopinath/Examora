import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, fetchStudentDashboard, updateStudentProfile } from '../api'
import { useAuth } from '../providers/AuthProvider'
import type { StudentAcademicSummary } from '../types/dashboard'

export function StudentProfilePage() {
  const { session, userDetails, refreshProfile } = useAuth()
  const profile = userDetails?.profile

  const [fullName, setFullName] = useState(profile?.full_name ?? '')
  const [phone, setPhone] = useState(profile?.phone ?? '')
  const [academic, setAcademic] = useState<StudentAcademicSummary | null>(null)
  const [academicError, setAcademicError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setFullName(profile?.full_name ?? '')
    setPhone(profile?.phone ?? '')
  }, [profile?.full_name, profile?.phone])

  useEffect(() => {
    if (!session) return
    let active = true
    void fetchStudentDashboard(session.access_token)
      .then((data) => {
        if (active) setAcademic(data.academic)
      })
      .catch((err) => {
        if (active) {
          setAcademicError(
            err instanceof ApiError ? err.message : 'Unable to load academic details.',
          )
        }
      })
    return () => {
      active = false
    }
  }, [session])

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (!session) return
    setError(null)
    setStatusMessage(null)

    if (fullName.trim().length < 2) {
      setError('Full name must be at least 2 characters.')
      return
    }

    setSaving(true)
    try {
      const res = await updateStudentProfile(session.access_token, {
        full_name: fullName.trim(),
        phone: phone.trim() || null,
      })
      await refreshProfile()
      setStatusMessage(res.message)
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Unable to update your profile.',
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mx-auto max-w-3xl px-6 py-10 space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Student Profile</h1>
          <p className="mt-2 text-sm text-slate-700">
            Update permitted personal details. Academic records are managed by
            your faculty.
          </p>
        </div>
        <Link
          to="/student/accessibility"
          className="rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100"
        >
          Accessibility preferences
        </Link>
      </div>

      <section
        aria-labelledby="personal-info-heading"
        className="rounded-md border border-slate-200 bg-white p-6"
      >
        <h2 id="personal-info-heading" className="text-lg font-semibold text-slate-900">
          Personal Information
        </h2>

        {statusMessage && (
          <div
            role="status"
            aria-live="polite"
            className="mt-4 rounded border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-slate-900"
          >
            {statusMessage}
          </div>
        )}
        {error && (
          <div
            role="alert"
            className="mt-4 rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900"
          >
            {error}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} noValidate className="mt-5 space-y-4">
          <div>
            <label htmlFor="sp-email" className="block text-sm font-medium text-slate-900">
              Email address (read-only)
            </label>
            <input
              id="sp-email"
              type="email"
              value={profile?.email ?? ''}
              disabled
              className="mt-1 block w-full rounded border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-600"
            />
          </div>
          <div>
            <label htmlFor="sp-name" className="block text-sm font-medium text-slate-900">
              Full name
            </label>
            <input
              id="sp-name"
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
            />
          </div>
          <div>
            <label htmlFor="sp-phone" className="block text-sm font-medium text-slate-900">
              Phone number (optional)
            </label>
            <input
              id="sp-phone"
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
            />
          </div>
          <button
            type="submit"
            disabled={saving}
            className="rounded bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60"
          >
            {saving ? 'Saving…' : 'Save personal details'}
          </button>
        </form>
      </section>

      <section
        aria-labelledby="academic-details-heading"
        className="rounded-md border border-slate-200 bg-white p-6"
      >
        <h2 id="academic-details-heading" className="text-lg font-semibold text-slate-900">
          Academic Details (Read-Only)
        </h2>
        {academicError && (
          <p role="alert" className="mt-2 text-sm text-amber-800">
            {academicError}
          </p>
        )}
        <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-slate-600">Roll number</dt>
            <dd className="font-medium text-slate-900">
              {academic?.roll_number ?? userDetails?.student_profile?.roll_number ?? 'Not set'}
            </dd>
          </div>
          <div>
            <dt className="text-slate-600">Course</dt>
            <dd className="font-medium text-slate-900">
              {academic?.course_name
                ? `${academic.course_name}${academic.course_code ? ` (${academic.course_code})` : ''}`
                : 'Not assigned'}
            </dd>
          </div>
          <div>
            <dt className="text-slate-600">Semester / Section</dt>
            <dd className="font-medium text-slate-900">
              {[academic?.semester, academic?.section].filter(Boolean).join(' / ') || 'Not set'}
            </dd>
          </div>
          <div>
            <dt className="text-slate-600">Extended time accommodation</dt>
            <dd className="font-medium text-slate-900">
              {academic?.extended_time_multiplier ?? userDetails?.student_profile?.extended_time_multiplier ?? 1.0}x
            </dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-slate-600">Enrolled subjects</dt>
            <dd className="mt-1 font-medium text-slate-900">
              {academic?.subjects.length
                ? academic.subjects.join(', ')
                : 'No subjects enrolled yet'}
            </dd>
          </div>
        </dl>
      </section>
    </div>
  )
}
