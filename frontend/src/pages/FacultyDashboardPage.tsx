import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, fetchFacultyDashboard } from '../api'
import { useAuth } from '../providers/AuthProvider'
import type { FacultyDashboardResponse } from '../types/dashboard'

function formatDateTime(value: string | null): string {
  if (!value) return 'Not scheduled'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString()
}

export function FacultyDashboardPage() {
  const { session, userDetails } = useAuth()
  const profile = userDetails?.profile
  const faculty = userDetails?.faculty_profile

  const [dashboard, setDashboard] = useState<FacultyDashboardResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadDashboard = useCallback(async () => {
    if (!session) return
    setLoading(true)
    setError(null)
    try {
      const data = await fetchFacultyDashboard(session.access_token)
      setDashboard(data)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Unable to load faculty dashboard.',
      )
    } finally {
      setLoading(false)
    }
  }, [session])

  useEffect(() => {
    void loadDashboard()
  }, [loadDashboard])

  const stats = dashboard?.stats

  return (
    <div className="mx-auto max-w-5xl px-6 py-10 space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Faculty Dashboard</h1>
          <p className="mt-2 text-slate-700">
            Welcome back, <strong className="font-semibold text-slate-900">{profile?.full_name}</strong>
            {faculty?.department ? ` — ${faculty.department}` : ''}.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link
            to="/faculty/students"
            className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:opacity-90"
          >
            Manage students
          </Link>
          <Link
            to="/faculty/profile"
            className="rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100"
          >
            Edit profile
          </Link>
        </div>
      </div>

      <section
        aria-labelledby="faculty-info-heading"
        className="rounded-md border border-slate-200 bg-white p-6"
      >
        <h2 id="faculty-info-heading" className="text-lg font-semibold text-slate-900">
          Faculty Information
        </h2>
        <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <dt className="text-slate-600">Employee ID</dt>
            <dd className="font-medium text-slate-900">{faculty?.employee_id ?? 'Not set'}</dd>
          </div>
          <div>
            <dt className="text-slate-600">Department</dt>
            <dd className="font-medium text-slate-900">{faculty?.department ?? 'Not set'}</dd>
          </div>
          <div>
            <dt className="text-slate-600">Designation</dt>
            <dd className="font-medium text-slate-900">{faculty?.designation ?? 'Not set'}</dd>
          </div>
          <div>
            <dt className="text-slate-600">Institution</dt>
            <dd className="font-medium text-slate-900">{faculty?.institution ?? 'Not set'}</dd>
          </div>
        </dl>
      </section>

      {error && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-4 rounded-md border border-amber-400 bg-amber-50 px-5 py-4 text-sm text-slate-900"
        >
          <span>
            <strong className="font-semibold">Error loading dashboard:</strong> {error}
          </span>
          <button
            type="button"
            onClick={() => void loadDashboard()}
            className="rounded border border-slate-300 bg-white px-3 py-1.5 font-medium text-slate-900 hover:bg-slate-100"
          >
            Retry
          </button>
        </div>
      )}

      {loading ? (
        <div
          role="status"
          aria-live="polite"
          className="rounded-md border border-slate-200 bg-white p-8 text-center text-sm text-slate-700"
        >
          Loading faculty statistics and activity…
        </div>
      ) : dashboard && (
        <>
          <dl
            aria-label="Faculty overview statistics"
            className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5"
          >
            {[
              { label: 'Students managed', value: stats?.total_students_managed ?? 0 },
              { label: 'Exams created', value: stats?.total_exams_created ?? 0 },
              { label: 'Draft / In review', value: stats?.draft_exams ?? 0 },
              { label: 'Scheduled', value: stats?.scheduled_exams ?? 0 },
              { label: 'Published', value: stats?.published_exams ?? 0 },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-md border border-slate-200 bg-white p-5"
              >
                <dt className="text-sm text-slate-600">{item.label}</dt>
                <dd className="mt-1 text-2xl font-bold text-slate-900">{item.value}</dd>
              </div>
            ))}
          </dl>

          <section
            aria-labelledby="faculty-quick-actions-heading"
            className="rounded-md border border-slate-200 bg-white p-6"
          >
            <h2 id="faculty-quick-actions-heading" className="text-lg font-semibold text-slate-900">
              Quick Actions
            </h2>
            <div className="mt-4 flex flex-wrap gap-3">
              <Link
                to="/faculty/students"
                className="rounded border border-slate-300 bg-slate-50 px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100"
              >
                Create or manage student accounts
              </Link>
              <Link
                to="/faculty/profile"
                className="rounded border border-slate-300 bg-slate-50 px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100"
              >
                Update department &amp; profile
              </Link>
              <Link
                to="/faculty/exams"
                className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:opacity-90"
              >
                Manage &amp; create examinations
              </Link>
            </div>
          </section>

          <div className="grid gap-6 lg:grid-cols-2">
            <section
              aria-labelledby="faculty-upcoming-heading"
              className="rounded-md border border-slate-200 bg-white p-6"
            >
              <h2 id="faculty-upcoming-heading" className="text-lg font-semibold text-slate-900">
                Upcoming Examinations ({stats?.upcoming_exams ?? 0})
              </h2>
              {dashboard.upcoming_exams.length === 0 ? (
                <p className="mt-3 text-sm text-slate-700">
                  No upcoming scheduled examinations yet.
                </p>
              ) : (
                <ul className="mt-4 divide-y divide-slate-200">
                  {dashboard.upcoming_exams.map((exam) => (
                    <li key={exam.id} className="py-3">
                      <div className="flex items-center justify-between gap-2">
                        <p className="font-medium text-slate-900">{exam.title}</p>
                        <span className="rounded border border-slate-300 px-2 py-0.5 text-xs text-slate-700">
                          {exam.status.replaceAll('_', ' ')}
                        </span>
                      </div>
                      <p className="text-xs text-slate-600">
                        {exam.subject_name ? `${exam.subject_name} · ` : ''}
                        Starts: {formatDateTime(exam.scheduled_start)} · {exam.duration_minutes} min
                        {exam.latest_accessibility_score !== null
                          ? ` · Score: ${exam.latest_accessibility_score}%`
                          : ''}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section
              aria-labelledby="faculty-submissions-heading"
              className="rounded-md border border-slate-200 bg-white p-6"
            >
              <h2 id="faculty-submissions-heading" className="text-lg font-semibold text-slate-900">
                Recent Student Submissions ({stats?.total_submissions ?? 0})
              </h2>
              {dashboard.recent_submissions.length === 0 ? (
                <p className="mt-3 text-sm text-slate-700">
                  No student submissions yet.
                </p>
              ) : (
                <ul className="mt-4 divide-y divide-slate-200">
                  {dashboard.recent_submissions.map((sub) => (
                    <li key={sub.attempt_id} className="py-3">
                      <div className="flex items-center justify-between gap-2">
                        <p className="font-medium text-slate-900">
                          {sub.student_name}
                          {sub.roll_number ? ` (${sub.roll_number})` : ''}
                        </p>
                        <span className="text-xs text-slate-600">
                          {sub.result_status?.replaceAll('_', ' ') ?? sub.status}
                        </span>
                      </div>
                      <p className="text-xs text-slate-600">
                        {sub.exam_title} · Submitted: {formatDateTime(sub.submitted_at)}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  )
}
