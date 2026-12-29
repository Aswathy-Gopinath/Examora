import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  ApiError,
  archiveFacultyExam,
  createFacultyExam,
  deleteDraftExam,
  fetchFacultyCourses,
  fetchFacultyExams,
  fetchFacultySubjects,
} from '../api'
import { useAuth } from '../providers/AuthProvider'
import type { CourseItem, SubjectItem } from '../types/auth'
import type {
  CreationSource,
  ExamListItem,
  ExamType,
  ResultsReleaseMode,
} from '../types/exams'

function formatDateTime(value?: string | null): string {
  if (!value) return 'Not scheduled'
  const dt = new Date(value)
  return Number.isNaN(dt.getTime()) ? value : dt.toLocaleString()
}

export function FacultyExamsPage() {
  const { session } = useAuth()
  const navigate = useNavigate()

  const [exams, setExams] = useState<ExamListItem[]>([])
  const [subjects, setSubjects] = useState<SubjectItem[]>([])
  const [courses, setCourses] = useState<CourseItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Create form state
  const [title, setTitle] = useState('')
  const [subjectId, setSubjectId] = useState('')
  const [description, setDescription] = useState('')
  const [instructions, setInstructions] = useState('')
  const [examType, setExamType] = useState<ExamType>('mcq')
  const [creationSource, setCreationSource] = useState<CreationSource>('manual')
  const [durationMinutes, setDurationMinutes] = useState('60')
  const [totalMarks, setTotalMarks] = useState('100')
  const [publishThreshold, setPublishThreshold] = useState('97')
  const [releaseMode, setReleaseMode] = useState<ResultsReleaseMode>('manual_publish')
  const [scheduledStart, setScheduledStart] = useState('')
  const [scheduledEnd, setScheduledEnd] = useState('')
  const [courseIds, setCourseIds] = useState<string[]>([])
  const [creating, setCreating] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)

  const loadData = useCallback(async () => {
    if (!session) return
    setLoading(true)
    setError(null)
    try {
      const [examRows, subRows, courseRows] = await Promise.all([
        fetchFacultyExams(session.access_token),
        fetchFacultySubjects(session.access_token),
        fetchFacultyCourses(session.access_token),
      ])
      setExams(examRows)
      setSubjects(subRows)
      setCourses(courseRows)
      if (!subjectId && subRows.length > 0) {
        setSubjectId(subRows[0].id)
      }
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Unable to load examinations.',
      )
    } finally {
      setLoading(false)
    }
  }, [session, subjectId])

  useEffect(() => {
    void loadData()
  }, [loadData])

  const toggleCourse = (id: string) => {
    setCourseIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    )
  }

  const handleCreate = async (event: FormEvent) => {
    event.preventDefault()
    if (!session) return
    setFormError(null)

    if (title.trim().length < 2) {
      setFormError('Examination title must be at least 2 characters.')
      return
    }
    if (!subjectId) {
      setFormError('Select a subject (create one first under Students → Classes & Subjects Setup).')
      return
    }
    const duration = Number(durationMinutes)
    const marks = Number(totalMarks)
    const threshold = Number(publishThreshold)
    if (Number.isNaN(duration) || duration <= 0) {
      setFormError('Duration must be greater than 0 minutes.')
      return
    }
    if (Number.isNaN(marks) || marks < 0) {
      setFormError('Maximum marks cannot be negative.')
      return
    }
    if (Number.isNaN(threshold) || threshold < 97 || threshold > 98) {
      setFormError('Publish threshold must be between 97% and 98%.')
      return
    }
    if (scheduledStart && scheduledEnd && new Date(scheduledEnd) <= new Date(scheduledStart)) {
      setFormError('Scheduled end time must be after start time.')
      return
    }

    setCreating(true)
    try {
      const created = await createFacultyExam(session.access_token, {
        title: title.trim(),
        subject_id: subjectId,
        description: description.trim() || null,
        instructions: instructions.trim() || null,
        exam_type: examType,
        creation_source: creationSource,
        duration_minutes: duration,
        total_marks: marks,
        publish_threshold: threshold,
        results_release_mode: releaseMode,
        scheduled_start: scheduledStart ? new Date(scheduledStart).toISOString() : null,
        scheduled_end: scheduledEnd ? new Date(scheduledEnd).toISOString() : null,
        course_ids: courseIds,
      })
      navigate(`/faculty/exams/${created.id}`)
    } catch (err) {
      setFormError(
        err instanceof ApiError ? err.message : 'Unable to create examination.',
      )
    } finally {
      setCreating(false)
    }
  }

  const handleArchive = async (examId: string) => {
    if (!session) return
    setBusyId(examId)
    setError(null)
    try {
      await archiveFacultyExam(session.access_token, examId)
      await loadData()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to archive exam.')
    } finally {
      setBusyId(null)
    }
  }

  const handleDelete = async (examId: string) => {
    if (!session) return
    setBusyId(examId)
    setError(null)
    try {
      await deleteDraftExam(session.access_token, examId)
      await loadData()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to delete draft.')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-6 py-10 space-y-8">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">Examinations</h1>
        <p className="mt-2 text-sm text-slate-700">
          Create draft examinations, upload PDF/DOC/DOCX question papers or build
          questions manually with images and LaTeX equations, schedule exams, and
          preview before accessibility analysis and publishing.
        </p>
      </div>

      <section
        aria-labelledby="create-exam-heading"
        className="rounded-md border border-slate-200 bg-white p-6"
      >
        <h2 id="create-exam-heading" className="text-lg font-semibold text-slate-900">
          Create Examination (Draft)
        </h2>

        {subjects.length === 0 && !loading && (
          <div className="mt-4 rounded border border-slate-300 bg-slate-50 px-4 py-3 text-sm text-slate-800">
            You do not have any subjects yet.{' '}
            <Link
              to="/faculty/students"
              className="font-medium text-blue-800 underline underline-offset-2"
            >
              Add a course and subject under Student Management
            </Link>{' '}
            before creating an examination.
          </div>
        )}

        {formError && (
          <div
            role="alert"
            className="mt-4 rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900"
          >
            {formError}
          </div>
        )}

        <form onSubmit={(e) => void handleCreate(e)} noValidate className="mt-5 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div className="sm:col-span-2">
              <label htmlFor="ex-title" className="block text-sm font-medium text-slate-900">
                Examination title (required)
              </label>
              <input
                id="ex-title"
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Mid-Semester Examination — Operating Systems"
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>

            <div>
              <label htmlFor="ex-subject" className="block text-sm font-medium text-slate-900">
                Subject (required)
              </label>
              <select
                id="ex-subject"
                value={subjectId}
                onChange={(e) => setSubjectId(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              >
                <option value="">Select subject</option>
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="ex-type" className="block text-sm font-medium text-slate-900">
                Examination type
              </label>
              <select
                id="ex-type"
                value={examType}
                onChange={(e) => setExamType(e.target.value as ExamType)}
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              >
                <option value="mcq">MCQ</option>
                <option value="descriptive">Descriptive</option>
                <option value="mixed">Mixed (MCQ + Descriptive)</option>
              </select>
            </div>

            <div>
              <label htmlFor="ex-source" className="block text-sm font-medium text-slate-900">
                Creation method
              </label>
              <select
                id="ex-source"
                value={creationSource}
                onChange={(e) => setCreationSource(e.target.value as CreationSource)}
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              >
                <option value="manual">Manual question editor</option>
                <option value="file_upload">Upload PDF / DOC / DOCX</option>
              </select>
            </div>

            <div>
              <label htmlFor="ex-release" className="block text-sm font-medium text-slate-900">
                Result release mode
              </label>
              <select
                id="ex-release"
                value={releaseMode}
                onChange={(e) => setReleaseMode(e.target.value as ResultsReleaseMode)}
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              >
                <option value="manual_publish">Manual publish after review</option>
                <option value="instant_mcq">Instant MCQ result after submit</option>
              </select>
            </div>

            <div>
              <label htmlFor="ex-duration" className="block text-sm font-medium text-slate-900">
                Duration (minutes)
              </label>
              <input
                id="ex-duration"
                type="number"
                min="1"
                max="600"
                value={durationMinutes}
                onChange={(e) => setDurationMinutes(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>

            <div>
              <label htmlFor="ex-marks" className="block text-sm font-medium text-slate-900">
                Maximum marks
              </label>
              <input
                id="ex-marks"
                type="number"
                min="0"
                step="0.5"
                value={totalMarks}
                onChange={(e) => setTotalMarks(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>

            <div>
              <label htmlFor="ex-threshold" className="block text-sm font-medium text-slate-900">
                Accessibility target (97–98%)
              </label>
              <input
                id="ex-threshold"
                type="number"
                min="97"
                max="98"
                step="0.5"
                value={publishThreshold}
                onChange={(e) => setPublishThreshold(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>

            <div>
              <label htmlFor="ex-start" className="block text-sm font-medium text-slate-900">
                Scheduled start (optional)
              </label>
              <input
                id="ex-start"
                type="datetime-local"
                value={scheduledStart}
                onChange={(e) => setScheduledStart(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>

            <div>
              <label htmlFor="ex-end" className="block text-sm font-medium text-slate-900">
                Scheduled end (optional)
              </label>
              <input
                id="ex-end"
                type="datetime-local"
                value={scheduledEnd}
                onChange={(e) => setScheduledEnd(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
          </div>

          {courses.length > 0 && (
            <fieldset className="space-y-2">
              <legend className="text-sm font-medium text-slate-900">
                Assign to courses / classes (optional)
              </legend>
              <div className="flex flex-wrap gap-4 text-sm text-slate-900">
                {courses.map((c) => (
                  <label key={c.id} className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={courseIds.includes(c.id)}
                      onChange={() => toggleCourse(c.id)}
                    />
                    {c.name} ({c.code})
                  </label>
                ))}
              </div>
            </fieldset>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="ex-desc" className="block text-sm font-medium text-slate-900">
                Description (optional)
              </label>
              <textarea
                id="ex-desc"
                rows={2}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="ex-inst" className="block text-sm font-medium text-slate-900">
                Instructions (read aloud to students)
              </label>
              <textarea
                id="ex-inst"
                rows={2}
                value={instructions}
                onChange={(e) => setInstructions(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={creating || subjects.length === 0}
            className="rounded bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60"
          >
            {creating ? 'Creating draft…' : 'Create draft & open editor'}
          </button>
        </form>
      </section>

      <section
        aria-labelledby="exam-list-heading"
        className="rounded-md border border-slate-200 bg-white p-6 space-y-4"
      >
        <div className="flex items-center justify-between gap-4">
          <h2 id="exam-list-heading" className="text-lg font-semibold text-slate-900">
            Your Examinations ({exams.length})
          </h2>
          <button
            type="button"
            onClick={() => void loadData()}
            disabled={loading}
            className="rounded border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm font-medium text-slate-900 hover:bg-slate-100 disabled:opacity-60"
          >
            Refresh
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900"
          >
            {error}
          </div>
        )}

        {loading ? (
          <p role="status" className="text-sm text-slate-700">
            Loading examinations…
          </p>
        ) : exams.length === 0 ? (
          <p className="text-sm text-slate-700">
            No examinations created yet. Use the form above to start your first draft.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-slate-700">
                  <th className="py-2 pr-4 font-semibold">Title &amp; Subject</th>
                  <th className="py-2 pr-4 font-semibold">Type</th>
                  <th className="py-2 pr-4 font-semibold">Content</th>
                  <th className="py-2 pr-4 font-semibold">Schedule</th>
                  <th className="py-2 pr-4 font-semibold">Status</th>
                  <th className="py-2 font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody>
                {exams.map((exam) => (
                  <tr key={exam.id} className="border-b border-slate-100 align-top">
                    <td className="py-3 pr-4">
                      <div className="font-medium text-slate-900">{exam.title}</div>
                      <div className="text-xs text-slate-600">
                        {exam.subject_name ?? 'Subject'} &middot; {exam.duration_minutes} min &middot;{' '}
                        {exam.total_marks} marks
                      </div>
                    </td>
                    <td className="py-3 pr-4 text-slate-800">
                      {exam.exam_type.toUpperCase()}
                    </td>
                    <td className="py-3 pr-4 text-slate-700">
                      {exam.question_count} Q &middot; {exam.file_count} file(s)
                    </td>
                    <td className="py-3 pr-4 text-xs text-slate-700">
                      {formatDateTime(exam.scheduled_start)}
                    </td>
                    <td className="py-3 pr-4">
                      <span className="rounded border border-slate-300 bg-slate-50 px-2 py-0.5 text-xs font-medium text-slate-900">
                        {exam.status.replaceAll('_', ' ')}
                      </span>
                    </td>
                    <td className="py-3">
                      <div className="flex flex-wrap gap-1.5">
                        <Link
                          to={`/faculty/exams/${exam.id}`}
                          className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-900 hover:bg-slate-100"
                        >
                          Edit
                        </Link>
                        <Link
                          to={`/faculty/exams/${exam.id}/accessibility`}
                          className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-900 hover:bg-slate-100"
                        >
                          Audit
                        </Link>
                        <Link
                          to={`/faculty/exams/${exam.id}/preview`}
                          className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-900 hover:bg-slate-100"
                        >
                          Preview
                        </Link>
                        {exam.status !== 'archived' && (
                          <button
                            type="button"
                            disabled={busyId === exam.id}
                            onClick={() => void handleArchive(exam.id)}
                            className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-900 hover:bg-slate-100 disabled:opacity-60"
                          >
                            Archive
                          </button>
                        )}
                        {exam.status === 'draft' && (
                          <button
                            type="button"
                            disabled={busyId === exam.id}
                            onClick={() => void handleDelete(exam.id)}
                            className="rounded border border-amber-400 bg-amber-50 px-2.5 py-1 text-xs font-medium text-slate-900 hover:bg-amber-100 disabled:opacity-60"
                          >
                            Delete
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
