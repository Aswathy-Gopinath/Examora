import { useCallback, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ApiError, commitExtractedQuestions, runFileExtraction } from '../api'
import { useAuth } from '../providers/AuthProvider'
import type {
  CommitExtractionResponse,
  ExtractedQuestionDraft,
  ExtractionPreviewResponse,
} from '../types/ingestion'

interface EditableDraft extends ExtractedQuestionDraft {
  approved: boolean
}

export function FacultyExtractionReviewPage() {
  const { examId, fileId } = useParams<{ examId: string; fileId: string }>()
  const { session } = useAuth()

  const [preview, setPreview] = useState<ExtractionPreviewResponse | null>(null)
  const [drafts, setDrafts] = useState<EditableDraft[]>([])
  const [replaceExisting, setReplaceExisting] = useState(false)
  const [extracting, setExtracting] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [commitResult, setCommitResult] = useState<CommitExtractionResponse | null>(null)

  const handleRunExtraction = useCallback(async () => {
    if (!session || !examId || !fileId) return
    setExtracting(true)
    setError(null)
    setCommitResult(null)
    try {
      const data = await runFileExtraction(session.access_token, examId, fileId)
      setPreview(data)
      setDrafts(
        data.questions.map((q) => ({
          ...q,
          options: q.options.map((o, idx) => ({ ...o, is_correct: idx === 0 })),
          approved: true,
        })),
      )
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Unable to extract document content.',
      )
    } finally {
      setExtracting(false)
    }
  }, [session, examId, fileId])

  const updateDraft = (index: number, patch: Partial<EditableDraft>) => {
    setDrafts((prev) =>
      prev.map((item, i) => (i === index ? { ...item, ...patch } : item)),
    )
  }

  const toggleImageOnDraft = (draftIdx: number, imgTempId: string) => {
    setDrafts((prev) =>
      prev.map((item, i) => {
        if (i !== draftIdx) return item
        const has = item.image_temp_ids.includes(imgTempId)
        return {
          ...item,
          image_temp_ids: has
            ? item.image_temp_ids.filter((id) => id !== imgTempId)
            : [...item.image_temp_ids, imgTempId],
        }
      }),
    )
  }

  const handleCommit = async () => {
    if (!session || !examId || !fileId || !preview) return
    const selected = drafts.filter((d) => d.approved && d.stem_text.trim())
    if (selected.length === 0) {
      setError('Select at least one non-empty question to save.')
      return
    }

    const imgPathByTempId = new Map(
      preview.images
        .filter((img) => Boolean(img.storage_path))
        .map((img) => [img.temp_id, img.storage_path as string]),
    )

    setSaving(true)
    setError(null)
    try {
      const res = await commitExtractedQuestions(session.access_token, examId, fileId, {
        replace_existing_extracted: replaceExisting,
        questions: selected.map((d) => ({
          question_type: d.question_type,
          stem_text: d.stem_text.trim(),
          stem_source: d.stem_source,
          marks: Number(d.marks) || 1,
          ocr_confidence: d.ocr_confidence,
          options:
            d.question_type === 'mcq'
              ? d.options
                  .filter((o) => o.option_text.trim())
                  .map((o) => ({
                    label: o.label,
                    option_text: o.option_text.trim(),
                    is_correct: Boolean(o.is_correct),
                  }))
              : [],
          equations: d.equations
            .filter((eq) => eq.latex_source.trim())
            .map((eq) => ({
              position_token: eq.position_token,
              latex_source: eq.latex_source.trim(),
              source_type: eq.source_type,
            })),
          staging_image_paths: d.image_temp_ids
            .map((id) => imgPathByTempId.get(id))
            .filter((p): p is string => Boolean(p)),
        })),
      })
      setCommitResult(res)
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Unable to save extracted questions.',
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-6 py-10 space-y-8">
      <div>
        <Link to={`/faculty/exams/${examId}`} className="text-sm font-medium text-blue-800 underline">
          &larr; Back to examination editor
        </Link>
        <h1 className="mt-2 text-3xl font-bold text-slate-900">
          Document Extraction &amp; OCR Review
        </h1>
        <p className="mt-2 text-sm text-slate-700">
          Run real PyMuPDF / DOCX / Tesseract OCR extraction on the uploaded source
          paper. The original uploaded file is never overwritten. Always review and
          correct extracted text, numbering, marks, equations, and images before
          saving them into the examination.
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => void handleRunExtraction()}
          disabled={extracting}
          className="rounded bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60"
        >
          {extracting
            ? 'Extracting content…'
            : preview
              ? 'Re-run extraction'
              : 'Start extraction'}
        </button>
      </div>

      {error && (
        <div role="alert" className="rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900">
          {error}
        </div>
      )}

      {commitResult && (
        <div role="status" aria-live="polite" className="rounded border border-blue-300 bg-blue-50 px-4 py-3 text-sm text-slate-900 space-y-2">
          <p className="font-semibold">{commitResult.message}</p>
          <Link to={`/faculty/exams/${examId}`} className="font-medium text-blue-800 underline">
            Return to examination editor to review &amp; edit saved questions
          </Link>
        </div>
      )}

      {preview && (
        <>
          <section aria-labelledby="extraction-summary-heading" className="rounded-md border border-slate-200 bg-white p-6 space-y-4">
            <h2 id="extraction-summary-heading" className="text-lg font-semibold text-slate-900">
              Extraction Summary: {preview.original_filename}
            </h2>
            <dl className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <dt className="text-slate-600">Pages / Questions detected</dt>
                <dd className="font-medium text-slate-900">
                  {preview.page_count} page(s) · {preview.questions.length} question(s)
                </dd>
              </div>
              <div>
                <dt className="text-slate-600">OCR status</dt>
                <dd className="font-medium text-slate-900">
                  {preview.ocr_used
                    ? `Used (avg ${preview.avg_ocr_confidence ?? 'n/a'}%)`
                    : preview.ocr_available
                      ? 'Not needed'
                      : 'Tesseract not installed'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-600">Images / Tables</dt>
                <dd className="font-medium text-slate-900">
                  {preview.images.length} image(s) · {preview.tables.length} table(s)
                </dd>
              </div>
              <div>
                <dt className="text-slate-600">Legacy .doc converter</dt>
                <dd className="font-medium text-slate-900">
                  {preview.libreoffice_available ? 'LibreOffice available' : 'Not installed'}
                </dd>
              </div>
            </dl>

            {preview.warnings.length > 0 && (
              <div role="alert" className="rounded border border-amber-400 bg-amber-50 p-4 text-sm text-slate-900">
                <p className="font-semibold">Warnings requiring review:</p>
                <ul className="mt-1 list-disc pl-5 space-y-0.5">
                  {preview.warnings.map((w, i) => (
                    <li key={i}>{w}</li>
                  ))}
                </ul>
              </div>
            )}

            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-700">
                    <th className="py-1.5 pr-3">Page</th>
                    <th className="py-1.5 pr-3">Chars</th>
                    <th className="py-1.5 pr-3">Scanned</th>
                    <th className="py-1.5 pr-3">OCR Conf.</th>
                    <th className="py-1.5 pr-3">Images</th>
                    <th className="py-1.5 pr-3">Tables</th>
                    <th className="py-1.5">Notes</th>
                  </tr>
                </thead>
                <tbody>
                  {preview.pages.map((p) => (
                    <tr key={p.page_number} className="border-b border-slate-100">
                      <td className="py-1.5 pr-3 font-medium">{p.page_number}</td>
                      <td className="py-1.5 pr-3">{p.char_count}</td>
                      <td className="py-1.5 pr-3">{p.is_scanned ? 'Yes' : 'No'}</td>
                      <td className="py-1.5 pr-3">{p.ocr_confidence !== null ? `${p.ocr_confidence}%` : '—'}</td>
                      <td className="py-1.5 pr-3">{p.image_count}</td>
                      <td className="py-1.5 pr-3">{p.table_count}</td>
                      <td className="py-1.5 text-amber-800">{p.warning ?? 'OK'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {preview.tables.length > 0 && (
            <section aria-labelledby="tables-heading" className="rounded-md border border-slate-200 bg-white p-6 space-y-4">
              <h2 id="tables-heading" className="text-lg font-semibold text-slate-900">
                Extracted Tables ({preview.tables.length})
              </h2>
              {preview.tables.map((tbl, idx) => (
                <div key={idx} className="overflow-x-auto rounded border border-slate-200 p-2">
                  <p className="mb-2 text-xs font-medium text-slate-600">Page {tbl.page_number}</p>
                  <table className="w-full border-collapse text-xs">
                    <tbody>
                      {tbl.rows.map((row, rIdx) => (
                        <tr key={rIdx} className="border-b border-slate-100">
                          {row.map((cell, cIdx) => (
                            <td key={cIdx} className="border-r border-slate-100 px-2 py-1">
                              {cell}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
            </section>
          )}

          <section aria-labelledby="review-questions-heading" className="rounded-md border border-slate-200 bg-white p-6 space-y-5">
            <h2 id="review-questions-heading" className="text-lg font-semibold text-slate-900">
              Review &amp; Approve Extracted Questions ({drafts.filter((d) => d.approved).length} selected)
            </h2>

            {drafts.map((q, idx) => (
              <div key={q.temp_id} className="rounded border border-slate-200 p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <label className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                    <input
                      type="checkbox"
                      checked={q.approved}
                      onChange={(e) => updateDraft(idx, { approved: e.target.checked })}
                    />
                    Include Question {q.question_number} ({q.source_location ?? `Page ${q.page_number}`})
                  </label>
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <label>
                      No.:
                      <input
                        type="number"
                        min="1"
                        value={q.question_number}
                        onChange={(e) =>
                          updateDraft(idx, { question_number: Number(e.target.value) || 1 })
                        }
                        className="ml-1 w-16 rounded border border-slate-300 px-1.5 py-1"
                      />
                    </label>
                    <label>
                      Marks:
                      <input
                        type="number"
                        min="0.5"
                        step="0.5"
                        value={q.marks}
                        onChange={(e) => updateDraft(idx, { marks: Number(e.target.value) || 1 })}
                        className="ml-1 w-16 rounded border border-slate-300 px-1.5 py-1"
                      />
                    </label>
                    <select
                      aria-label="Question type"
                      value={q.question_type}
                      onChange={(e) =>
                        updateDraft(idx, {
                          question_type: e.target.value as 'mcq' | 'descriptive',
                        })
                      }
                      className="rounded border border-slate-300 bg-white px-2 py-1"
                    >
                      <option value="mcq">MCQ</option>
                      <option value="descriptive">Descriptive</option>
                    </select>
                  </div>
                </div>

                {q.warnings.length > 0 && (
                  <p className="text-xs text-amber-800">{q.warnings.join(' ')}</p>
                )}

                <textarea
                  rows={3}
                  aria-label={`Question ${q.question_number} text`}
                  value={q.stem_text}
                  onChange={(e) => updateDraft(idx, { stem_text: e.target.value })}
                  className="w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
                />

                {q.question_type === 'mcq' && q.options.length > 0 && (
                  <div className="space-y-1.5 pl-2">
                    {q.options.map((o, oIdx) => (
                      <div key={o.label} className="flex items-center gap-2 text-sm">
                        <input
                          type="radio"
                          name={`correct-${q.temp_id}`}
                          checked={Boolean(o.is_correct)}
                          onChange={() =>
                            updateDraft(idx, {
                              options: q.options.map((item, k) => ({
                                ...item,
                                is_correct: k === oIdx,
                              })),
                            })
                          }
                        />
                        <strong className="w-5">{o.label}.</strong>
                        <input
                          type="text"
                          value={o.option_text}
                          onChange={(e) =>
                            updateDraft(idx, {
                              options: q.options.map((item, k) =>
                                k === oIdx ? { ...item, option_text: e.target.value } : item,
                              ),
                            })
                          }
                          className="flex-1 rounded border border-slate-300 px-2.5 py-1 text-sm"
                        />
                      </div>
                    ))}
                  </div>
                )}

                {q.equations.length > 0 && (
                  <div className="space-y-1 text-xs">
                    <p className="font-medium text-slate-700">Detected math expressions (unverified drafts):</p>
                    {q.equations.map((eq, eIdx) => (
                      <div key={eIdx} className="flex items-center gap-2">
                        <span className="font-mono">{eq.position_token}</span>
                        <input
                          type="text"
                          value={eq.latex_source}
                          onChange={(e) =>
                            updateDraft(idx, {
                              equations: q.equations.map((it, k) =>
                                k === eIdx ? { ...it, latex_source: e.target.value } : it,
                              ),
                            })
                          }
                          className="flex-1 rounded border border-slate-300 px-2 py-1 font-mono"
                        />
                      </div>
                    ))}
                  </div>
                )}

                {preview.images.length > 0 && (
                  <div className="space-y-2 border-t border-slate-100 pt-2">
                    <p className="text-xs font-medium text-slate-700">Attach extracted images:</p>
                    <div className="flex flex-wrap gap-3">
                      {preview.images.map((img) => (
                        <label
                          key={img.temp_id}
                          className="flex items-center gap-2 rounded border border-slate-200 p-2 text-xs"
                        >
                          <input
                            type="checkbox"
                            checked={q.image_temp_ids.includes(img.temp_id)}
                            onChange={() => toggleImageOnDraft(idx, img.temp_id)}
                          />
                          {img.signed_url && (
                            <img
                              src={img.signed_url}
                              alt={img.filename}
                              className="h-12 w-12 object-contain"
                            />
                          )}
                          <span>{img.filename} (p.{img.page_number})</span>
                        </label>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))}

            <label className="flex items-center gap-2 text-sm text-slate-900">
              <input
                type="checkbox"
                checked={replaceExisting}
                onChange={(e) => setReplaceExisting(e.target.checked)}
              />
              Replace previously imported questions from uploaded documents (prevents duplicates on re-import)
            </label>

            <button
              type="button"
              onClick={() => void handleCommit()}
              disabled={saving || drafts.filter((d) => d.approved).length === 0}
              className="rounded bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60"
            >
              {saving ? 'Saving approved questions…' : 'Approve & save selected questions'}
            </button>
          </section>
        </>
      )}
    </div>
  )
}
