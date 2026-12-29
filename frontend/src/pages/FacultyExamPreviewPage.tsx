import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ApiError, fetchFacultyExamDetail } from '../api'
import { useAuth } from '../providers/AuthProvider'
import type { ExamDetailResponse } from '../types/exams'

export function FacultyExamPreviewPage() {
  const { examId } = useParams<{ examId: string }>()
  const { session } = useAuth()
  const [exam, setExam] = useState<ExamDetailResponse | null>(null)
  const [showKeys, setShowKeys] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!session || !examId) return
    let active = true
    setLoading(true)
    void fetchFacultyExamDetail(session.access_token, examId)
      .then((data) => {
        if (active) setExam(data)
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof ApiError ? err.message : 'Unable to load preview.')
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [session, examId])

  if (loading) {
    return (
      <div role="status" className="mx-auto max-w-4xl px-6 py-12 text-sm text-slate-700">
        Loading preview…
      </div>
    )
  }

  if (error || !exam) {
    return (
      <div className="mx-auto max-w-4xl px-6 py-12">
        <p role="alert" className="text-sm text-amber-800">{error ?? 'Examination not found.'}</p>
        <Link to="/faculty/exams" className="mt-4 inline-block text-sm font-medium text-blue-800 underline">
          Back to examinations
        </Link>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-4xl px-6 py-10 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Link to={`/faculty/exams/${exam.id}`} className="text-sm font-medium text-blue-800 underline">
          &larr; Back to editor
        </Link>
        <label className="flex items-center gap-2 text-sm text-slate-900">
          <input
            type="checkbox"
            checked={showKeys}
            onChange={(e) => setShowKeys(e.target.checked)}
          />
          Show faculty answer keys &amp; rubrics
        </label>
      </div>

      <article className="rounded-md border border-slate-300 bg-white p-8 space-y-6">
        <header className="border-b border-slate-200 pb-4">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
            Faculty Preview &middot; Status: {exam.status.replaceAll('_', ' ')}
          </p>
          <h1 className="mt-1 text-3xl font-bold text-slate-900">{exam.title}</h1>
          <p className="mt-2 text-sm text-slate-700">
            Subject: <strong>{exam.subject_name}</strong> &middot; Type:{' '}
            {exam.exam_type.toUpperCase()} &middot; Duration:{' '}
            <strong>{exam.duration_minutes} minutes</strong> &middot; Marks:{' '}
            <strong>{exam.computed_marks_sum}</strong> / {exam.total_marks}
          </p>
          {exam.scheduled_start && (
            <p className="mt-1 text-xs text-slate-600">
              Scheduled: {new Date(exam.scheduled_start).toLocaleString()}
              {exam.scheduled_end ? ` – ${new Date(exam.scheduled_end).toLocaleString()}` : ''}
            </p>
          )}
        </header>

        {exam.instructions && (
          <section aria-labelledby="preview-inst">
            <h2 id="preview-inst" className="text-base font-semibold text-slate-900">
              Instructions
            </h2>
            <p className="mt-1 text-sm text-slate-800 whitespace-pre-wrap">{exam.instructions}</p>
          </section>
        )}

        {exam.files.length > 0 && (
          <section aria-labelledby="preview-files" className="rounded border border-slate-200 bg-slate-50 p-4">
            <h2 id="preview-files" className="text-sm font-semibold text-slate-900">
              Uploaded Source Question Paper(s)
            </h2>
            <ul className="mt-2 space-y-1 text-sm">
              {exam.files.map((f) => (
                <li key={f.id}>
                  {f.signed_url ? (
                    <a href={f.signed_url} target="_blank" rel="noreferrer" className="text-blue-800 underline">
                      {f.original_filename}
                    </a>
                  ) : (
                    f.original_filename
                  )}{' '}
                  ({f.file_type.toUpperCase()})
                </li>
              ))}
            </ul>
          </section>
        )}

        <section aria-labelledby="preview-questions" className="space-y-6">
          <h2 id="preview-questions" className="text-lg font-semibold text-slate-900">
            Questions ({exam.questions.length})
          </h2>
          {exam.questions.length === 0 ? (
            <p className="text-sm text-slate-700">No manual questions added yet.</p>
          ) : (
            <ol className="space-y-6">
              {exam.questions.map((q, idx) => (
                <li key={q.id} className="border-t border-slate-200 pt-4 space-y-3">
                  <div className="flex items-start justify-between gap-4">
                    <h3 className="text-base font-semibold text-slate-900">
                      Question {idx + 1}
                    </h3>
                    <span className="text-sm font-medium text-slate-700">
                      [{q.marks} {q.marks === 1 ? 'mark' : 'marks'}]
                    </span>
                  </div>
                  <p className="text-sm text-slate-900 whitespace-pre-wrap">{q.stem_text}</p>

                  {q.equations.length > 0 && (
                    <div className="space-y-1 text-sm">
                      {q.equations.map((eq) => (
                        <div key={eq.id} className="rounded bg-slate-50 px-3 py-2 font-mono text-xs text-slate-900">
                          {eq.position_token}: {eq.latex_source}
                          {eq.speech_text && (
                            <span className="block font-sans text-slate-600 mt-0.5">
                              Spoken: &ldquo;{eq.speech_text}&rdquo;
                            </span>
                          )}
                        </div>
                      ))}
                    </div>
                  )}

                  {q.images.length > 0 && (
                    <div className="space-y-3">
                      {q.images.map((img) => (
                        <figure key={img.id} className="rounded border border-slate-200 p-3">
                          {img.signed_url && (
                            <img
                              src={img.signed_url}
                              alt={img.alt_text_short ?? 'Question figure'}
                              className="max-h-64 rounded object-contain"
                            />
                          )}
                          <figcaption className="mt-2 text-xs text-slate-700">
                            {img.description_detailed ?? img.alt_text_short ?? 'Description pending'}
                          </figcaption>
                        </figure>
                      ))}
                    </div>
                  )}

                  {q.options.length > 0 && (
                    <ul className="space-y-1 pl-4 text-sm text-slate-900">
                      {q.options.map((o) => (
                        <li key={o.id}>
                          <strong>{o.label}.</strong> {o.option_text}
                          {showKeys && o.is_correct && (
                            <span className="ml-2 font-semibold text-blue-800">(Correct)</span>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}

                  {showKeys && (q.explanation || q.grading_rubric) && (
                    <div className="rounded border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-slate-900">
                      {q.explanation && <p><strong>Explanation:</strong> {q.explanation}</p>}
                      {q.grading_rubric && <p><strong>Rubric:</strong> {q.grading_rubric}</p>}
                    </div>
                  )}
                </li>
              ))}
            </ol>
          )}
        </section>
      </article>
    </div>
  )
}
