import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  ApiError,
  fetchAccessibilityHistory,
  fetchLatestAccessibilityReport,
  publishExam,
  runAccessibilityAnalysis,
} from '../api'
import { useAuth } from '../providers/AuthProvider'
import type {
  AccessibilityReportHistoryItem,
  AccessibilityReportResponse,
  IssueSeverity,
} from '../types/accessibility'

const STATUS_LABELS: Record<string, string> = {
  eligible_to_publish: 'Eligible to publish',
  blocked_critical: 'Blocked — critical issues unresolved',
  needs_fixes: 'Needs improvements before publishing',
}

export function FacultyAccessibilityPage() {
  const { examId } = useParams<{ examId: string }>()
  const { session } = useAuth()

  const [report, setReport] = useState<AccessibilityReportResponse | null>(null)
  const [history, setHistory] = useState<AccessibilityReportHistoryItem[]>([])
  const [loading, setLoading] = useState(true)
  const [analyzing, setAnalyzing] = useState(false)
  const [publishing, setPublishing] = useState(false)
  const [severityFilter, setSeverityFilter] = useState<'all' | IssueSeverity>('all')
  const [categoryFilter, setCategoryFilter] = useState<string>('all')
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const loadExisting = useCallback(async () => {
    if (!session || !examId) return
    setLoading(true)
    setError(null)
    try {
      const [latest, hist] = await Promise.all([
        fetchLatestAccessibilityReport(session.access_token, examId),
        fetchAccessibilityHistory(session.access_token, examId),
      ])
      setReport(latest)
      setHistory(hist)
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Unable to load accessibility reports.',
      )
    } finally {
      setLoading(false)
    }
  }, [session, examId])

  useEffect(() => {
    void loadExisting()
  }, [loadExisting])

  const handleAnalyze = async () => {
    if (!session || !examId) return
    setAnalyzing(true)
    setMessage(null)
    setError(null)
    try {
      const fresh = await runAccessibilityAnalysis(session.access_token, examId)
      setReport(fresh)
      const hist = await fetchAccessibilityHistory(session.access_token, examId)
      setHistory(hist)
      setMessage('Accessibility validation completed and saved.')
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Unable to run accessibility analysis.',
      )
    } finally {
      setAnalyzing(false)
    }
  }

  const handlePublish = async () => {
    if (!session || !examId) return
    setPublishing(true)
    setMessage(null)
    setError(null)
    try {
      const res = await publishExam(session.access_token, examId)
      setMessage(res.message)
      await loadExisting()
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Unable to publish examination.',
      )
    } finally {
      setPublishing(false)
    }
  }

  const criticalIssues = report?.issues.filter((i) => i.severity === 'critical') ?? []
  const filteredIssues = (report?.issues ?? []).filter((i) => {
    if (severityFilter !== 'all' && i.severity !== severityFilter) return false
    if (categoryFilter !== 'all' && i.category !== categoryFilter) return false
    return true
  })

  return (
    <div className="mx-auto max-w-5xl px-6 py-10 space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link to={`/faculty/exams/${examId}`} className="text-sm font-medium text-blue-800 underline">
            &larr; Back to examination editor
          </Link>
          <h1 className="mt-2 text-3xl font-bold text-slate-900">
            Accessibility Analysis
          </h1>
          <p className="mt-1 text-sm text-slate-700">
            {report?.exam_title ?? 'Rule-based WCAG 2.2-aligned examination validation'}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => void handleAnalyze()}
            disabled={analyzing}
            className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60"
          >
            {analyzing ? 'Analysing…' : report ? 'Re-run analysis' : 'Run accessibility analysis'}
          </button>
          <button
            type="button"
            onClick={() => void handlePublish()}
            disabled={publishing || !report?.publish_eligible}
            className="rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {publishing ? 'Publishing…' : 'Publish examination'}
          </button>
        </div>
      </div>

      <div className="rounded border border-slate-300 bg-slate-50 px-4 py-3 text-sm text-slate-800">
        <strong>Important scope notice:</strong>{' '}
        {report?.disclaimer ??
          'This score is an internal automated and human-verified readiness metric. It is NOT proof of complete WCAG 2.2 compliance; manual testing with assistive technologies is still required.'}
      </div>

      {message && (
        <div role="status" aria-live="polite" className="rounded border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-slate-900">
          {message}
        </div>
      )}
      {error && (
        <div role="alert" className="rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900">
          {error}
        </div>
      )}

      {loading ? (
        <p role="status" className="text-sm text-slate-700">Loading analysis reports…</p>
      ) : !report ? (
        <div className="rounded-md border border-slate-200 bg-white p-8 text-sm text-slate-700">
          No accessibility analysis has been run for this examination yet. Click{' '}
          <strong>Run accessibility analysis</strong> above to validate the exam.
        </div>
      ) : (
        <>
          {/* Summary cards */}
          <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-md border border-slate-200 bg-white p-5">
              <dt className="text-sm text-slate-600">Overall Score</dt>
              <dd className="mt-1 text-3xl font-bold text-slate-900">
                {report.overall_score.toFixed(1)}%
              </dd>
            </div>
            <div className="rounded-md border border-slate-200 bg-white p-5">
              <dt className="text-sm text-slate-600">Required Threshold</dt>
              <dd className="mt-1 text-3xl font-bold text-slate-900">
                {report.publish_threshold.toFixed(1)}%
              </dd>
            </div>
            <div className="rounded-md border border-slate-200 bg-white p-5">
              <dt className="text-sm text-slate-600">Critical Blockers</dt>
              <dd className="mt-1 text-3xl font-bold text-slate-900">
                {report.critical_issue_count}
              </dd>
            </div>
            <div className="rounded-md border border-slate-200 bg-white p-5">
              <dt className="text-sm text-slate-600">Validation Status</dt>
              <dd className="mt-1 text-sm font-semibold text-slate-900">
                {STATUS_LABELS[report.validation_status] ?? report.validation_status}
              </dd>
            </div>
          </dl>

          {/* Category-wise scores */}
          <section aria-labelledby="categories-heading" className="rounded-md border border-slate-200 bg-white p-6">
            <h2 id="categories-heading" className="text-lg font-semibold text-slate-900">
              Category-Wise Scores
            </h2>
            <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {report.categories.map((cat) => (
                <div key={cat.category} className="rounded border border-slate-200 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium text-slate-900">{cat.label}</span>
                    <span className="text-base font-bold text-slate-900">{cat.score.toFixed(0)}%</span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    Weight: {cat.weight}% · {cat.issue_count} issue(s)
                    {cat.critical_count > 0 ? ` (${cat.critical_count} critical)` : ''}
                  </p>
                </div>
              ))}
            </div>
          </section>

          {/* Critical unresolved issues separated */}
          {criticalIssues.length > 0 && (
            <section
              aria-labelledby="critical-issues-heading"
              className="rounded-md border border-amber-500 bg-amber-50 p-6 space-y-3"
            >
              <h2 id="critical-issues-heading" className="text-lg font-semibold text-slate-900">
                Critical Unresolved Issues ({criticalIssues.length}) — Publishing Blocked
              </h2>
              <ul className="space-y-3">
                {criticalIssues.map((iss, idx) => (
                  <li key={idx} className="rounded border border-amber-300 bg-white p-4 text-sm space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <strong className="text-slate-900">{iss.title}</strong>
                      <span className="text-xs font-medium text-slate-700">
                        {iss.wcag_reference ?? iss.category.replaceAll('_', ' ')}
                      </span>
                    </div>
                    <p className="text-slate-700">{iss.description}</p>
                    <p className="text-slate-900">
                      <strong>Fix:</strong> {iss.recommendation}
                    </p>
                    <div className="flex flex-wrap gap-3 text-xs text-slate-600 pt-1">
                      <span>Affected: {iss.affected_groups.join(', ') || 'All students'}</span>
                      {iss.requires_manual_verification && (
                        <span className="font-medium text-slate-900">Manual verification required</span>
                      )}
                      {iss.question_id && (
                        <Link to={`/faculty/exams/${examId}`} className="font-medium text-blue-800 underline">
                          Open Question {iss.question_number ?? ''} in editor
                        </Link>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {/* All detected issues with filters */}
          <section aria-labelledby="all-issues-heading" className="rounded-md border border-slate-200 bg-white p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 id="all-issues-heading" className="text-lg font-semibold text-slate-900">
                All Detected Issues ({filteredIssues.length} / {report.issues.length})
              </h2>
              <div className="flex flex-wrap gap-2 text-xs">
                <select
                  aria-label="Filter by severity"
                  value={severityFilter}
                  onChange={(e) => setSeverityFilter(e.target.value as 'all' | IssueSeverity)}
                  className="rounded border border-slate-300 bg-white px-2.5 py-1.5"
                >
                  <option value="all">All severities</option>
                  <option value="critical">Critical</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
                <select
                  aria-label="Filter by category"
                  value={categoryFilter}
                  onChange={(e) => setCategoryFilter(e.target.value)}
                  className="rounded border border-slate-300 bg-white px-2.5 py-1.5"
                >
                  <option value="all">All categories</option>
                  {report.categories.map((c) => (
                    <option key={c.category} value={c.category}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {filteredIssues.length === 0 ? (
              <p className="text-sm text-slate-700">No issues match the selected filter.</p>
            ) : (
              <ul className="divide-y divide-slate-200 text-sm">
                {filteredIssues.map((iss, idx) => (
                  <li key={idx} className="py-3 space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-slate-900">
                        [{iss.severity.toUpperCase()}] {iss.title}
                      </span>
                      <span className="text-xs text-slate-600">
                        {iss.category.replaceAll('_', ' ')}
                        {iss.page_number ? ` · Page ${iss.page_number}` : ''}
                        {iss.question_number ? ` · Q${iss.question_number}` : ''}
                      </span>
                    </div>
                    <p className="text-slate-700">{iss.description}</p>
                    <p className="text-slate-900">
                      <strong>Recommendation:</strong> {iss.recommendation}
                    </p>
                    <p className="text-xs text-slate-600">
                      Affected groups: {iss.affected_groups.join(', ') || 'General'}
                      {iss.wcag_reference ? ` · ${iss.wcag_reference}` : ''}
                      {iss.requires_manual_verification ? ' · Manual review required' : ''}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>

          {/* Per-student readiness matrix */}
          {report.student_readiness.length > 0 && (
            <section aria-labelledby="student-readiness-heading" className="rounded-md border border-slate-200 bg-white p-6">
              <h2 id="student-readiness-heading" className="text-lg font-semibold text-slate-900">
                Per-Student Readiness ({report.student_readiness.length})
              </h2>
              <div className="mt-4 overflow-x-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-700">
                      <th className="py-2 pr-4 font-semibold">Student</th>
                      <th className="py-2 pr-4 font-semibold">Visual Profile</th>
                      <th className="py-2 pr-4 font-semibold">Readiness</th>
                      <th className="py-2 pr-4 font-semibold">Blockers</th>
                      <th className="py-2 font-semibold">Notes</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.student_readiness.map((s) => (
                      <tr key={s.student_id} className="border-b border-slate-100">
                        <td className="py-2 pr-4 font-medium text-slate-900">
                          {s.full_name} {s.roll_number ? `(${s.roll_number})` : ''}
                        </td>
                        <td className="py-2 pr-4 text-slate-700">
                          {s.blindness_type.replaceAll('_', ' ')}
                        </td>
                        <td className="py-2 pr-4 font-semibold text-slate-900">
                          {s.readiness_score.toFixed(0)}%
                        </td>
                        <td className="py-2 pr-4 text-slate-900">{s.blocking_issues_count}</td>
                        <td className="py-2 text-xs text-slate-700">{s.notes.join(' ')}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          {/* Checks not evaluated automatically */}
          <section aria-labelledby="not-evaluated-heading" className="rounded-md border border-slate-200 bg-white p-6 space-y-3">
            <h2 id="not-evaluated-heading" className="text-lg font-semibold text-slate-900">
              Checks Not Fully Evaluated Automatically
            </h2>
            <ul className="space-y-2 text-sm">
              {report.not_evaluated_checks.map((chk, idx) => (
                <li key={idx} className="rounded border border-slate-200 bg-slate-50 p-3">
                  <p className="font-medium text-slate-900">{chk.check_name}</p>
                  <p className="text-xs text-slate-700 mt-0.5">{chk.reason}</p>
                  <p className="text-xs text-slate-900 mt-0.5">
                    <strong>Manual action:</strong> {chk.manual_action}
                  </p>
                </li>
              ))}
            </ul>
          </section>

          {/* Historical reports */}
          {history.length > 0 && (
            <section aria-labelledby="history-heading" className="rounded-md border border-slate-200 bg-white p-6">
              <h2 id="history-heading" className="text-lg font-semibold text-slate-900">
                Validation History ({history.length})
              </h2>
              <ul className="mt-3 divide-y divide-slate-100 text-xs">
                {history.map((h) => (
                  <li key={h.report_id} className="py-2 flex flex-wrap items-center justify-between gap-2">
                    <span>
                      {h.created_at ? new Date(h.created_at).toLocaleString() : h.report_id}
                    </span>
                    <span className="font-medium text-slate-900">
                      Score: {h.overall_score.toFixed(1)}% (target {h.threshold_applied.toFixed(1)}%) ·{' '}
                      {h.critical_issue_count} critical ·{' '}
                      {h.publish_eligible ? 'Eligible' : 'Blocked'}
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}
    </div>
  )
}
