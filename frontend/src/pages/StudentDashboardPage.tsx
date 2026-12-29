import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, fetchStudentDashboard } from '../api'
import { useAuth } from '../providers/AuthProvider'
import type { StudentDashboardResponse } from '../types/dashboard'

function formatDateTime(value: string | null): string {
  if (!value) return 'Not scheduled'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString()
}

export function StudentDashboardPage() {
  const { session, userDetails } = useAuth()
  const profile = userDetails?.profile
  const prefs = userDetails?.accessibility_profile

  const [dashboard, setDashboard] = useState<StudentDashboardResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadDashboard = useCallback(async () => {
    if (!session) return
    setLoading(true)
    setError(null)
    try {
      const data = await fetchStudentDashboard(session.access_token)
      setDashboard(data)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Unable to load your dashboard. Please try again.',
      )
    } finally {
      setLoading(false)
    }
  }, [session])

  useEffect(() => {
    void loadDashboard()
  }, [loadDashboard])

  const summary = dashboard?.summary

  return (
    <div className="mx-auto max-w-5xl px-6 py-10 space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Student Dashboard</h1>
          <p className="mt-2 text-slate-700">
            Welcome back, <strong className="font-semibold text-slate-900">{profile?.full_name}</strong>.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link
            to="/student/accessibility"
            className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:opacity-90"
          >
            Accessibility settings
          </Link>
          <Link
            to="/student/profile"
            className="rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100"
          >
            Edit profile
          </Link>
        </div>
      </div>

      <section
        aria-labelledby="student-info-heading"
        className="rounded-md border border-slate-200 bg-white p-6"
      >
        <h2 id="student-info-heading" className="text-lg font-semibold text-slate-900">
          Student Information
        </h2>
        <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <dt className="text-slate-600">Roll number</dt>
            <dd className="font-medium text-slate-900">
              {dashboard?.academic.roll_number ?? userDetails?.student_profile?.roll_number ?? 'Not set'}
            </dd>
          </div>
          <div>
            <dt className="text-slate-600">Course</dt>
            <dd className="font-medium text-slate-900">
              {dashboard?.academic.course_name ?? 'Not assigned'}
            </dd>
          </div>
          <div>
            <dt className="text-slate-600">Semester / Section</dt>
            <dd className="font-medium text-slate-900">
              {[dashboard?.academic.semester, dashboard?.academic.section]
                .filter(Boolean)
                .join(' / ') || 'Not set'}
            </dd>
          </div>
          <div>
            <dt className="text-slate-600">Active accessibility profile</dt>
            <dd className="font-medium text-slate-900">
              {prefs?.blindness_type?.replaceAll('_', ' ') ?? 'none'}
              {prefs?.voice_assistant_enabled ? ' · Voice on' : ''}
            </dd>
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
          Loading your examinations and results…
        </div>
      ) : dashboard && (
        <>
          <dl
            aria-label="Examination summary counts"
            className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5"
          >
            {[
              { label: 'Assigned exams', value: summary?.assigned_count ?? 0 },
              { label: 'Upcoming', value: summary?.upcoming_count ?? 0 },
              { label: 'Available now', value: summary?.available_count ?? 0 },
              { label: 'Completed', value: summary?.completed_count ?? 0 },
              { label: 'Published results', value: summary?.published_results_count ?? 0 },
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
            aria-labelledby="available-exams-heading"
            className="rounded-md border border-slate-200 bg-white p-6"
          >
            <h2 id="available-exams-heading" className="text-lg font-semibold text-slate-900">
              Available Examinations
            </h2>
            {dashboard.available_exams.length === 0 ? (
              <p className="mt-3 text-sm text-slate-700">
                No examinations are open right now.
              </p>
            ) : (
              <ul className="mt-4 divide-y divide-slate-200">
                {dashboard.available_exams.map((exam) => (
                  <li key={exam.id} className="py-4 flex flex-wrap items-center justify-between gap-4">
                    <div>
                      <h3 className="font-semibold text-slate-900">{exam.title}</h3>
                      <p className="mt-1 text-sm text-slate-700">
                        {exam.subject_name ? `${exam.subject_name} · ` : ''}
                        {exam.exam_type.toUpperCase()} · {exam.duration_minutes} min ·{' '}
                        {exam.total_marks} marks
                      </p>
                      <p className="mt-1 text-xs text-slate-600">
                        Window: {formatDateTime(exam.scheduled_start)} &ndash;{' '}
                        {formatDateTime(exam.scheduled_end)}
                      </p>
                    </div>
                    <span className="rounded border border-slate-300 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-900">
                      {exam.attempt_status === 'in_progress'
                        ? 'In progress'
                        : 'Exam window ready (runner coming soon)'}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section
            aria-labelledby="upcoming-exams-heading"
            className="rounded-md border border-slate-200 bg-white p-6"
          >
            <h2 id="upcoming-exams-heading" className="text-lg font-semibold text-slate-900">
              Upcoming Examinations &amp; Schedules
            </h2>
            {dashboard.upcoming_exams.length === 0 ? (
              <p className="mt-3 text-sm text-slate-700">
                No upcoming scheduled examinations at the moment.
              </p>
            ) : (
              <ul className="mt-4 divide-y divide-slate-200">
                {dashboard.upcoming_exams.map((exam) => (
                  <li key={exam.id} className="py-4">
                    <h3 className="font-semibold text-slate-900">{exam.title}</h3>
                    <p className="mt-1 text-sm text-slate-700">
                      {exam.subject_name ? `${exam.subject_name} · ` : ''}
                      {exam.exam_type.toUpperCase()} · {exam.duration_minutes} min ·{' '}
                      {exam.total_marks} marks
                    </p>
                    <p className="mt-1 text-xs text-slate-600">
                      Starts: {formatDateTime(exam.scheduled_start)}
                      {exam.scheduled_end ? ` · Ends: ${formatDateTime(exam.scheduled_end)}` : ''}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <div className="grid gap-6 lg:grid-cols-2">
            <section
              aria-labelledby="completed-exams-heading"
              className="rounded-md border border-slate-200 bg-white p-6"
            >
              <h2 id="completed-exams-heading" className="text-lg font-semibold text-slate-900">
                Completed Examinations
              </h2>
              {dashboard.completed_exams.length === 0 ? (
                <p className="mt-3 text-sm text-slate-700">
                  You have not completed any examinations yet.
                </p>
              ) : (
                <ul className="mt-4 divide-y divide-slate-200">
                  {dashboard.completed_exams.map((exam) => (
                    <li key={exam.id} className="py-3">
                      <p className="font-medium text-slate-900">{exam.title}</p>
                      <p className="text-xs text-slate-600">
                        Status: {exam.attempt_status?.replaceAll('_', ' ')} · Submitted:{' '}
                        {formatDateTime(exam.submitted_at)}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section
              aria-labelledby="published-results-heading"
              className="rounded-md border border-slate-200 bg-white p-6"
            >
              <h2 id="published-results-heading" className="text-lg font-semibold text-slate-900">
                Published Results
              </h2>
              {dashboard.published_results.length === 0 ? (
                <p className="mt-3 text-sm text-slate-700">
                  No published results available yet.
                </p>
              ) : (
                <ul className="mt-4 divide-y divide-slate-200">
                  {dashboard.published_results.map((res) => (
                    <li key={res.attempt_id} className="py-3">
                      <div className="flex items-center justify-between gap-3">
                        <p className="font-medium text-slate-900">{res.exam_title}</p>
                        <p className="font-semibold text-slate-900">
                          {res.total_score} / {res.max_score}
                        </p>
                      </div>
                      <p className="text-xs text-slate-600">
                        MCQ: {res.mcq_score} · Descriptive: {res.descriptive_score} · Published:{' '}
                        {formatDateTime(res.published_at)}
                      </p>
                      {res.overall_feedback && (
                        <p className="mt-1 text-sm text-slate-700">{res.overall_feedback}</p>
                      )}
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
