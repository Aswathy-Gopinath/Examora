import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  ApiError,
  addExamQuestion,
  addQuestionEquation,
  archiveFacultyExam,
  deleteExamQuestion,
  deleteQuestionEquation,
  deleteQuestionImage,
  deleteSourcePaperFile,
  fetchFacultyCourses,
  fetchFacultyExamDetail,
  markFacultyExamDraft,
  reorderExamQuestions,
  updateExamQuestion,
  updateFacultyExam,
  updateQuestionImage,
  uploadQuestionImageFile,
  uploadSourcePaperFile,
} from '../api'
import { useAuth } from '../providers/AuthProvider'
import type { CourseItem } from '../types/auth'
import type {
  ExamDetailResponse,
  OptionLabel,
  QuestionItem,
  QuestionOptionInput,
  QuestionType,
} from '../types/exams'

const DEFAULT_OPTIONS: QuestionOptionInput[] = [
  { label: 'A', option_text: '', is_correct: true },
  { label: 'B', option_text: '', is_correct: false },
  { label: 'C', option_text: '', is_correct: false },
  { label: 'D', option_text: '', is_correct: false },
]

function toLocalInput(iso?: string | null): string {
  if (!iso) return ''
  const dt = new Date(iso)
  if (Number.isNaN(dt.getTime())) return ''
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`
}

export function FacultyExamEditorPage() {
  const { examId } = useParams<{ examId: string }>()
  const { session } = useAuth()

  const [exam, setExam] = useState<ExamDetailResponse | null>(null)
  const [courses, setCourses] = useState<CourseItem[]>([])
  const [loading, setLoading] = useState(true)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Metadata edit state
  const [title, setTitle] = useState('')
  const [instructions, setInstructions] = useState('')
  const [durationMinutes, setDurationMinutes] = useState('60')
  const [totalMarks, setTotalMarks] = useState('100')
  const [scheduledStart, setScheduledStart] = useState('')
  const [scheduledEnd, setScheduledEnd] = useState('')
  const [courseIds, setCourseIds] = useState<string[]>([])
  const [savingMeta, setSavingMeta] = useState(false)

  // Source paper upload state
  const [paperFile, setPaperFile] = useState<File | null>(null)
  const [uploadingPaper, setUploadingPaper] = useState(false)

  // Question editor state
  const [editingQuestionId, setEditingQuestionId] = useState<string | null>(null)
  const [qType, setQType] = useState<QuestionType>('mcq')
  const [qStem, setQStem] = useState('')
  const [qMarks, setQMarks] = useState('1')
  const [qOptions, setQOptions] = useState<QuestionOptionInput[]>(DEFAULT_OPTIONS)
  const [qExplanation, setQExplanation] = useState('')
  const [qRubric, setQRubric] = useState('')
  const [savingQ, setSavingQ] = useState(false)

  // Per-question image & equation inline state
  const [activeEqQuestionId, setActiveEqQuestionId] = useState<string | null>(null)
  const [eqLatex, setEqLatex] = useState('')
  const [eqSpeech, setEqSpeech] = useState('')
  const [eqToken, setEqToken] = useState('')
  const [activeImgQuestionId, setActiveImgQuestionId] = useState<string | null>(null)
  const [imgFile, setImgFile] = useState<File | null>(null)
  const [imgAlt, setImgAlt] = useState('')
  const [imgDesc, setImgDesc] = useState('')

  const syncForm = (data: ExamDetailResponse) => {
    setExam(data)
    setTitle(data.title)
    setInstructions(data.instructions ?? '')
    setDurationMinutes(String(data.duration_minutes))
    setTotalMarks(String(data.total_marks))
    setScheduledStart(toLocalInput(data.scheduled_start))
    setScheduledEnd(toLocalInput(data.scheduled_end))
    setCourseIds(data.course_ids)
  }

  const loadExam = useCallback(async () => {
    if (!session || !examId) return
    setLoading(true)
    setError(null)
    try {
      const [detail, courseRows] = await Promise.all([
        fetchFacultyExamDetail(session.access_token, examId),
        fetchFacultyCourses(session.access_token),
      ])
      syncForm(detail)
      setCourses(courseRows)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to load examination.')
    } finally {
      setLoading(false)
    }
  }, [session, examId])

  useEffect(() => {
    void loadExam()
  }, [loadExam])

  const handleSaveMeta = async (event: FormEvent) => {
    event.preventDefault()
    if (!session || !examId) return
    setError(null)
    setMessage(null)
    setSavingMeta(true)
    try {
      const updated = await updateFacultyExam(session.access_token, examId, {
        title: title.trim(),
        instructions: instructions.trim() || null,
        duration_minutes: Number(durationMinutes),
        total_marks: Number(totalMarks),
        scheduled_start: scheduledStart ? new Date(scheduledStart).toISOString() : null,
        scheduled_end: scheduledEnd ? new Date(scheduledEnd).toISOString() : null,
        course_ids: courseIds,
      })
      syncForm(updated)
      setMessage('Examination details and schedule saved.')
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to save examination details.')
    } finally {
      setSavingMeta(false)
    }
  }

  const handlePaperUpload = async (event: FormEvent) => {
    event.preventDefault()
    if (!session || !examId || !paperFile) return
    setError(null)
    setMessage(null)
    setUploadingPaper(true)
    try {
      await uploadSourcePaperFile(session.access_token, examId, paperFile)
      setPaperFile(null)
      setMessage('Source question paper uploaded to private storage.')
      await loadExam()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to upload file.')
    } finally {
      setUploadingPaper(false)
    }
  }

  const resetQuestionForm = () => {
    setEditingQuestionId(null)
    setQType(exam?.exam_type === 'descriptive' ? 'descriptive' : 'mcq')
    setQStem('')
    setQMarks('1')
    setQOptions(DEFAULT_OPTIONS.map((o) => ({ ...o })))
    setQExplanation('')
    setQRubric('')
  }

  const startEditQuestion = (q: QuestionItem) => {
    setEditingQuestionId(q.id)
    setQType(q.question_type)
    setQStem(q.stem_text)
    setQMarks(String(q.marks))
    setQExplanation(q.explanation ?? '')
    setQRubric(q.grading_rubric ?? '')
    if (q.question_type === 'mcq' && q.options.length > 0) {
      setQOptions(
        q.options.map((o) => ({
          label: o.label as OptionLabel,
          option_text: o.option_text,
          latex_source: o.latex_source,
          is_correct: o.is_correct,
        })),
      )
    } else {
      setQOptions(DEFAULT_OPTIONS.map((o) => ({ ...o })))
    }
  }

  const handleSaveQuestion = async (event: FormEvent) => {
    event.preventDefault()
    if (!session || !examId) return
    setError(null)
    setMessage(null)

    if (!qStem.trim()) {
      setError('Enter the question text.')
      return
    }
    const cleanOptions =
      qType === 'mcq'
        ? qOptions.filter((o) => o.option_text.trim().length > 0)
        : []
    if (qType === 'mcq' && cleanOptions.length < 2) {
      setError('Provide at least two MCQ options.')
      return
    }

    setSavingQ(true)
    try {
      const payload = {
        question_type: qType,
        stem_text: qStem.trim(),
        marks: Number(qMarks) || 1,
        options: cleanOptions.map((o) => ({
          ...o,
          option_text: o.option_text.trim(),
        })),
        explanation: qExplanation.trim() || null,
        grading_rubric: qRubric.trim() || null,
      }
      const updated = editingQuestionId
        ? await updateExamQuestion(session.access_token, editingQuestionId, payload)
        : await addExamQuestion(session.access_token, examId, payload)
      syncForm(updated)
      setMessage(editingQuestionId ? 'Question updated.' : 'Question added.')
      resetQuestionForm()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to save question.')
    } finally {
      setSavingQ(false)
    }
  }

  const handleMoveQuestion = async (index: number, direction: -1 | 1) => {
    if (!session || !exam) return
    const nextIdx = index + direction
    if (nextIdx < 0 || nextIdx >= exam.questions.length) return
    const ids = exam.questions.map((q) => q.id)
    const [moved] = ids.splice(index, 1)
    ids.splice(nextIdx, 0, moved)
    try {
      const updated = await reorderExamQuestions(session.access_token, exam.id, ids)
      syncForm(updated)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to reorder questions.')
    }
  }

  const handleAddEquation = async (event: FormEvent, questionId: string) => {
    event.preventDefault()
    if (!session || !eqLatex.trim()) return
    setError(null)
    try {
      await addQuestionEquation(session.access_token, questionId, {
        position_token: eqToken.trim() || null,
        latex_source: eqLatex.trim(),
        speech_text: eqSpeech.trim() || null,
        speech_override: Boolean(eqSpeech.trim()),
        verified: Boolean(eqSpeech.trim()),
      })
      setActiveEqQuestionId(null)
      setEqLatex('')
      setEqSpeech('')
      setEqToken('')
      setMessage('LaTeX equation added.')
      await loadExam()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to add equation.')
    }
  }

  const handleUploadImage = async (event: FormEvent, questionId: string) => {
    event.preventDefault()
    if (!session || !imgFile) return
    setError(null)
    try {
      await uploadQuestionImageFile(
        session.access_token,
        questionId,
        imgFile,
        imgAlt.trim() || undefined,
        imgDesc.trim() || undefined,
      )
      setActiveImgQuestionId(null)
      setImgFile(null)
      setImgAlt('')
      setImgDesc('')
      setMessage('Question image uploaded.')
      await loadExam()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to upload image.')
    }
  }

  if (loading) {
    return (
      <div role="status" className="mx-auto max-w-5xl px-6 py-12 text-sm text-slate-700">
        Loading examination editor…
      </div>
    )
  }

  if (!exam) {
    return (
      <div className="mx-auto max-w-5xl px-6 py-12">
        <p role="alert" className="text-sm text-amber-800">{error ?? 'Examination not found.'}</p>
        <Link to="/faculty/exams" className="mt-4 inline-block text-sm font-medium text-blue-800 underline">
          Back to examinations
        </Link>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-5xl px-6 py-10 space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link to="/faculty/exams" className="text-sm font-medium text-blue-800 underline">
            &larr; All examinations
          </Link>
          <h1 className="mt-2 text-3xl font-bold text-slate-900">{exam.title}</h1>
          <p className="mt-1 text-sm text-slate-700">
            {exam.subject_name} &middot; Status:{' '}
            <strong>{exam.status.replaceAll('_', ' ')}</strong> &middot; Question
            marks sum: <strong>{exam.computed_marks_sum}</strong> / {exam.total_marks}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to={`/faculty/exams/${exam.id}/accessibility`}
            className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:opacity-90"
          >
            Accessibility check &amp; publish
          </Link>
          <Link
            to={`/faculty/exams/${exam.id}/images`}
            className="rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100"
          >
            AI image review
          </Link>
          <Link
            to={`/faculty/exams/${exam.id}/preview`}
            className="rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100"
          >
            Preview exam
          </Link>
          {exam.status !== 'published' && exam.status !== 'draft' && (
            <button
              type="button"
              onClick={() =>
                session &&
                void markFacultyExamDraft(session.access_token, exam.id).then(syncForm)
              }
              className="rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100"
            >
              Move to draft
            </button>
          )}
          {exam.status !== 'archived' && (
            <button
              type="button"
              onClick={() =>
                session &&
                void archiveFacultyExam(session.access_token, exam.id).then(syncForm)
              }
              className="rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100"
            >
              Archive
            </button>
          )}
        </div>
      </div>

      <div className="rounded border border-slate-300 bg-slate-50 px-4 py-3 text-sm text-slate-800">
        Publishing is locked until the upcoming <strong>Accessibility Analysis &amp; Publish Gate</strong> module verifies a {exam.publish_threshold}%+ score with zero critical issues.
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

      {/* Details & Scheduling */}
      <section aria-labelledby="exam-details-heading" className="rounded-md border border-slate-200 bg-white p-6">
        <h2 id="exam-details-heading" className="text-lg font-semibold text-slate-900">
          Details &amp; Scheduling
        </h2>
        <form onSubmit={(e) => void handleSaveMeta(e)} className="mt-4 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div className="sm:col-span-2">
              <label htmlFor="ed-title" className="block text-sm font-medium text-slate-900">Title</label>
              <input id="ed-title" type="text" value={title} onChange={(e) => setTitle(e.target.value)} className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900" />
            </div>
            <div>
              <label htmlFor="ed-dur" className="block text-sm font-medium text-slate-900">Duration (min)</label>
              <input id="ed-dur" type="number" min="1" value={durationMinutes} onChange={(e) => setDurationMinutes(e.target.value)} className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900" />
            </div>
            <div>
              <label htmlFor="ed-marks" className="block text-sm font-medium text-slate-900">Maximum marks</label>
              <input id="ed-marks" type="number" min="0" step="0.5" value={totalMarks} onChange={(e) => setTotalMarks(e.target.value)} className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900" />
            </div>
            <div>
              <label htmlFor="ed-start" className="block text-sm font-medium text-slate-900">Scheduled start</label>
              <input id="ed-start" type="datetime-local" value={scheduledStart} onChange={(e) => setScheduledStart(e.target.value)} className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900" />
            </div>
            <div>
              <label htmlFor="ed-end" className="block text-sm font-medium text-slate-900">Scheduled end</label>
              <input id="ed-end" type="datetime-local" value={scheduledEnd} onChange={(e) => setScheduledEnd(e.target.value)} className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900" />
            </div>
          </div>
          {courses.length > 0 && (
            <fieldset className="space-y-2">
              <legend className="text-sm font-medium text-slate-900">Assigned courses</legend>
              <div className="flex flex-wrap gap-4 text-sm text-slate-900">
                {courses.map((c) => (
                  <label key={c.id} className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={courseIds.includes(c.id)}
                      onChange={() =>
                        setCourseIds((prev) =>
                          prev.includes(c.id) ? prev.filter((x) => x !== c.id) : [...prev, c.id],
                        )
                      }
                    />
                    {c.name} ({c.code})
                  </label>
                ))}
              </div>
            </fieldset>
          )}
          <div>
            <label htmlFor="ed-inst" className="block text-sm font-medium text-slate-900">Instructions</label>
            <textarea id="ed-inst" rows={2} value={instructions} onChange={(e) => setInstructions(e.target.value)} className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900" />
          </div>
          <button type="submit" disabled={savingMeta} className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60">
            {savingMeta ? 'Saving…' : 'Save details & schedule'}
          </button>
        </form>
      </section>

      {/* Method A: Source Paper Upload */}
      <section aria-labelledby="upload-paper-heading" className="rounded-md border border-slate-200 bg-white p-6 space-y-4">
        <h2 id="upload-paper-heading" className="text-lg font-semibold text-slate-900">
          Option A: Upload Question Paper (PDF, DOC, DOCX)
        </h2>
        <form onSubmit={(e) => void handlePaperUpload(e)} className="flex flex-wrap items-end gap-3">
          <div>
            <label htmlFor="paper-file" className="block text-sm font-medium text-slate-900">
              Select file (max 50 MB)
            </label>
            <input
              id="paper-file"
              type="file"
              accept=".pdf,.doc,.docx"
              onChange={(e) => setPaperFile(e.target.files?.[0] ?? null)}
              className="mt-1 block text-sm text-slate-900"
            />
          </div>
          <button
            type="submit"
            disabled={!paperFile || uploadingPaper}
            className="rounded border border-slate-300 bg-slate-50 px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100 disabled:opacity-60"
          >
            {uploadingPaper ? 'Uploading…' : 'Upload to private storage'}
          </button>
        </form>

        {exam.files.length > 0 && (
          <ul className="divide-y divide-slate-200 text-sm">
            {exam.files.map((f) => (
              <li key={f.id} className="py-2 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <span className="font-medium text-slate-900">{f.original_filename}</span>{' '}
                  <span className="text-xs text-slate-600">
                    ({f.file_type.toUpperCase()} · {Math.round((f.file_size_bytes ?? 0) / 1024)} KB · {f.processing_status})
                  </span>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Link
                    to={`/faculty/exams/${exam.id}/files/${f.id}/review`}
                    className="rounded bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:opacity-90"
                  >
                    Extract &amp; review
                  </Link>
                  {f.signed_url && (
                    <a
                      href={f.signed_url}
                      target="_blank"
                      rel="noreferrer"
                      className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-blue-800 hover:bg-slate-100"
                    >
                      Open
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={() =>
                      session &&
                      void deleteSourcePaperFile(session.access_token, exam.id, f.id).then(loadExam)
                    }
                    className="rounded border border-amber-400 bg-amber-50 px-2.5 py-1 text-xs font-medium text-slate-900 hover:bg-amber-100"
                  >
                    Delete
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Method B: Manual Question Editor */}
      <section aria-labelledby="question-editor-heading" className="rounded-md border border-slate-200 bg-white p-6 space-y-6">
        <div className="flex items-center justify-between gap-3">
          <h2 id="question-editor-heading" className="text-lg font-semibold text-slate-900">
            Option B: Manual Question Editor ({exam.questions.length} questions)
          </h2>
          {editingQuestionId && (
            <button type="button" onClick={resetQuestionForm} className="text-sm font-medium text-blue-800 underline">
              Cancel edit
            </button>
          )}
        </div>

        <form onSubmit={(e) => void handleSaveQuestion(e)} noValidate className="rounded border border-slate-200 bg-slate-50 p-4 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="q-type" className="block text-sm font-medium text-slate-900">Question type</label>
              <select
                id="q-type"
                value={qType}
                onChange={(e) => setQType(e.target.value as QuestionType)}
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              >
                <option value="mcq">Multiple Choice (MCQ)</option>
                <option value="descriptive">Descriptive</option>
              </select>
            </div>
            <div>
              <label htmlFor="q-marks" className="block text-sm font-medium text-slate-900">Marks</label>
              <input
                id="q-marks"
                type="number"
                min="0.5"
                step="0.5"
                value={qMarks}
                onChange={(e) => setQMarks(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              />
            </div>
          </div>

          <div>
            <label htmlFor="q-stem" className="block text-sm font-medium text-slate-900">
              Question text (use placeholders like [[EQ_1]] for attached equations)
            </label>
            <textarea
              id="q-stem"
              rows={3}
              required
              value={qStem}
              onChange={(e) => setQStem(e.target.value)}
              className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
            />
          </div>

          {qType === 'mcq' && (
            <fieldset className="space-y-2">
              <legend className="text-sm font-medium text-slate-900">
                MCQ Options (stored with answer key isolated from students)
              </legend>
              {qOptions.map((opt, idx) => (
                <div key={opt.label} className="flex flex-wrap items-center gap-2">
                  <label className="flex items-center gap-1.5 text-sm font-medium text-slate-900 w-16">
                    <input
                      type="radio"
                      name="correct-option"
                      checked={opt.is_correct}
                      onChange={() =>
                        setQOptions((prev) =>
                          prev.map((item, i) => ({ ...item, is_correct: i === idx })),
                        )
                      }
                    />
                    {opt.label}
                  </label>
                  <input
                    type="text"
                    aria-label={`Option ${opt.label} text`}
                    value={opt.option_text}
                    onChange={(e) =>
                      setQOptions((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, option_text: e.target.value } : item,
                        ),
                      )
                    }
                    placeholder={`Option ${opt.label}`}
                    className="flex-1 min-w-[200px] rounded border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900"
                  />
                </div>
              ))}
            </fieldset>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="q-expl" className="block text-sm font-medium text-slate-900">
                Explanation (optional, post-exam review)
              </label>
              <input
                id="q-expl"
                type="text"
                value={qExplanation}
                onChange={(e) => setQExplanation(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="q-rubric" className="block text-sm font-medium text-slate-900">
                Grading rubric (optional)
              </label>
              <input
                id="q-rubric"
                type="text"
                value={qRubric}
                onChange={(e) => setQRubric(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900"
              />
            </div>
          </div>

          <button type="submit" disabled={savingQ} className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60">
            {savingQ ? 'Saving…' : editingQuestionId ? 'Update question' : 'Add question'}
          </button>
        </form>

        {/* Questions list */}
        <ol className="space-y-4">
          {exam.questions.map((q, idx) => (
            <li key={q.id} className="rounded border border-slate-200 p-4 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <span className="font-semibold text-slate-900">
                    Q{idx + 1}. ({q.question_type.toUpperCase()}, {q.marks} marks)
                  </span>
                  <p className="mt-1 text-sm text-slate-900 whitespace-pre-wrap">{q.stem_text}</p>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <button type="button" disabled={idx === 0} onClick={() => void handleMoveQuestion(idx, -1)} className="rounded border border-slate-300 px-2 py-1 text-xs disabled:opacity-40">
                    Up
                  </button>
                  <button type="button" disabled={idx === exam.questions.length - 1} onClick={() => void handleMoveQuestion(idx, 1)} className="rounded border border-slate-300 px-2 py-1 text-xs disabled:opacity-40">
                    Down
                  </button>
                  <button type="button" onClick={() => startEditQuestion(q)} className="rounded border border-slate-300 px-2 py-1 text-xs">
                    Edit
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveEqQuestionId(activeEqQuestionId === q.id ? null : q.id)}
                    className="rounded border border-slate-300 px-2 py-1 text-xs"
                  >
                    + LaTeX
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveImgQuestionId(activeImgQuestionId === q.id ? null : q.id)}
                    className="rounded border border-slate-300 px-2 py-1 text-xs"
                  >
                    + Image
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      session && void deleteExamQuestion(session.access_token, q.id).then(syncForm)
                    }
                    className="rounded border border-amber-400 bg-amber-50 px-2 py-1 text-xs"
                  >
                    Delete
                  </button>
                </div>
              </div>

              {q.options.length > 0 && (
                <ul className="pl-5 text-sm space-y-0.5 text-slate-800">
                  {q.options.map((o) => (
                    <li key={o.id}>
                      <strong>{o.label}.</strong> {o.option_text}{' '}
                      {o.is_correct && <span className="font-semibold text-blue-800">[Key]</span>}
                    </li>
                  ))}
                </ul>
              )}

              {q.equations.length > 0 && (
                <div className="space-y-1 border-t border-slate-100 pt-2 text-xs">
                  {q.equations.map((eq) => (
                    <div key={eq.id} className="flex flex-wrap items-center justify-between gap-2 rounded bg-slate-50 px-3 py-1.5">
                      <span>
                        <strong>{eq.position_token}</strong>: <code>{eq.latex_source}</code>
                        {eq.speech_text ? ` — Spoken: "${eq.speech_text}"` : ''} ({eq.verification_status})
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          session && void deleteQuestionEquation(session.access_token, eq.id).then(loadExam)
                        }
                        className="text-amber-800 underline"
                      >
                        Remove
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {q.images.length > 0 && (
                <div className="grid gap-3 border-t border-slate-100 pt-2 sm:grid-cols-2">
                  {q.images.map((img) => (
                    <div key={img.id} className="rounded border border-slate-200 p-2 text-xs space-y-1">
                      {img.signed_url && (
                        <img
                          src={img.signed_url}
                          alt={img.alt_text_short ?? 'Question diagram'}
                          className="max-h-36 rounded object-contain"
                        />
                      )}
                      <p><strong>Alt:</strong> {img.alt_text_short ?? 'Missing'}</p>
                      <p><strong>Description:</strong> {img.description_detailed ?? 'Missing'} ({img.verification_status})</p>
                      <div className="flex gap-2 pt-1">
                        {img.description_detailed && img.verification_status !== 'verified' && (
                          <button
                            type="button"
                            onClick={() =>
                              session &&
                              void updateQuestionImage(session.access_token, img.id, {
                                alt_text_short: img.alt_text_short,
                                description_detailed: img.description_detailed,
                                verified: true,
                              }).then(loadExam)
                            }
                            className="text-blue-800 underline"
                          >
                            Mark verified
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() =>
                            session && void deleteQuestionImage(session.access_token, img.id).then(loadExam)
                          }
                          className="text-amber-800 underline"
                        >
                          Remove
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {activeEqQuestionId === q.id && (
                <form onSubmit={(e) => void handleAddEquation(e, q.id)} className="rounded bg-slate-50 p-3 space-y-2 text-sm">
                  <div className="grid gap-2 sm:grid-cols-3">
                    <input type="text" value={eqToken} onChange={(e) => setEqToken(e.target.value)} placeholder="Token (e.g. [[EQ_1]])" className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                    <input type="text" required value={eqLatex} onChange={(e) => setEqLatex(e.target.value)} placeholder="LaTeX e.g. \frac{a}{b}" className="sm:col-span-2 rounded border border-slate-300 bg-white px-2.5 py-1.5 font-mono" />
                  </div>
                  <input type="text" value={eqSpeech} onChange={(e) => setEqSpeech(e.target.value)} placeholder="Spoken text override (optional, e.g. fraction a over b)" className="w-full rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <button type="submit" className="rounded bg-slate-900 px-3 py-1 text-xs font-medium text-white">Save equation</button>
                </form>
              )}

              {activeImgQuestionId === q.id && (
                <form onSubmit={(e) => void handleUploadImage(e, q.id)} className="rounded bg-slate-50 p-3 space-y-2 text-sm">
                  <input type="file" accept=".png,.jpg,.jpeg,.webp" onChange={(e) => setImgFile(e.target.files?.[0] ?? null)} className="block text-xs" />
                  <input type="text" value={imgAlt} onChange={(e) => setImgAlt(e.target.value)} placeholder="Short alt text" className="w-full rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <textarea rows={2} value={imgDesc} onChange={(e) => setImgDesc(e.target.value)} placeholder="Detailed accessible description (for voice assistant)" className="w-full rounded border border-slate-300 bg-white px-2.5 py-1.5" />
                  <button type="submit" disabled={!imgFile} className="rounded bg-slate-900 px-3 py-1 text-xs font-medium text-white disabled:opacity-50">Upload image</button>
                </form>
              )}
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}
