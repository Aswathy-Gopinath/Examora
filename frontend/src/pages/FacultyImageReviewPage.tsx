import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  ApiError,
  fetchExamImagesForReview,
  generateImageAiDescription,
  submitImageReview,
} from '../api'
import { useAuth } from '../providers/AuthProvider'
import type { ColorSafetyChoice, ImageReviewItem } from '../types/vision'

interface DraftEdit {
  alt: string
  description: string
  colorStatus: ColorSafetyChoice
  colorNotes: string
}

export function FacultyImageReviewPage() {
  const { examId } = useParams<{ examId: string }>()
  const { session } = useAuth()

  const [images, setImages] = useState<ImageReviewItem[]>([])
  const [edits, setEdits] = useState<Record<string, DraftEdit>>({})
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const syncEdits = (rows: ImageReviewItem[]) => {
    const next: Record<string, DraftEdit> = {}
    for (const r of rows) {
      next[r.id] = {
        alt: r.alt_text_short ?? '',
        description: r.description_detailed ?? '',
        colorStatus: (r.color_safety_status as ColorSafetyChoice) || 'unchecked',
        colorNotes: r.color_safety_notes ?? '',
      }
    }
    setEdits(next)
  }

  const loadImages = useCallback(async () => {
    if (!session || !examId) return
    setLoading(true)
    setError(null)
    try {
      const rows = await fetchExamImagesForReview(session.access_token, examId)
      setImages(rows)
      syncEdits(rows)
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Unable to load question images.',
      )
    } finally {
      setLoading(false)
    }
  }, [session, examId])

  useEffect(() => {
    void loadImages()
  }, [loadImages])

  const updateEdit = (imageId: string, patch: Partial<DraftEdit>) => {
    setEdits((prev) => ({
      ...prev,
      [imageId]: { ...prev[imageId], ...patch },
    }))
  }

  const handleGenerate = async (imageId: string, regenerate: boolean) => {
    if (!session) return
    setBusyId(imageId)
    setMessage(null)
    setError(null)
    try {
      const res = await generateImageAiDescription(
        session.access_token,
        imageId,
        regenerate,
      )
      setMessage(res.message)
      setImages((prev) =>
        prev.map((item) => (item.id === imageId ? res.image : item)),
      )
      updateEdit(imageId, {
        alt: res.image.alt_text_short ?? '',
        description: res.image.description_detailed ?? '',
        colorStatus: (res.image.color_safety_status as ColorSafetyChoice) || 'unchecked',
        colorNotes: res.image.color_safety_notes ?? '',
      })
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Gemini API description generation failed.',
      )
    } finally {
      setBusyId(null)
    }
  }

  const handleReviewAction = async (
    imageId: string,
    action: 'approve' | 'reject' | 'save_draft',
  ) => {
    if (!session) return
    const draft = edits[imageId]
    if (!draft) return
    setBusyId(imageId)
    setMessage(null)
    setError(null)
    try {
      const updated = await submitImageReview(session.access_token, imageId, {
        action,
        alt_text_short: draft.alt.trim() || null,
        description_detailed: draft.description.trim() || null,
        color_safety_status: draft.colorStatus,
        color_safety_notes: draft.colorNotes.trim() || null,
      })
      setImages((prev) =>
        prev.map((item) => (item.id === imageId ? updated : item)),
      )
      setMessage(
        action === 'approve'
          ? 'Description verified and approved for student access.'
          : action === 'reject'
            ? 'Description rejected and marked as needs_revision.'
            : 'Draft edits saved (not yet verified for students).',
      )
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Unable to save review decision.',
      )
    } finally {
      setBusyId(null)
    }
  }

  const geminiReady = images.length === 0 || images[0].gemini_configured

  return (
    <div className="mx-auto max-w-5xl px-6 py-10 space-y-8">
      <div>
        <Link to={`/faculty/exams/${examId}`} className="text-sm font-medium text-blue-800 underline">
          &larr; Back to examination editor
        </Link>
        <h1 className="mt-2 text-3xl font-bold text-slate-900">
          AI Visual Interpretation &amp; Faculty Review
        </h1>
        <p className="mt-2 text-sm text-slate-700">
          Generate factual Gemini AI draft descriptions for question images, charts,
          and diagrams. AI-generated text is always saved as <strong>ai_draft</strong>{' '}
          and is <strong>never</strong> shown to students or eligible for publishing
          until you review and approve it.
        </p>
      </div>

      {!loading && !geminiReady && (
        <div role="alert" className="rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900">
          <strong>Gemini API not configured:</strong> Add <code>GEMINI_API_KEY</code>{' '}
          in <code>backend/.env</code> (backend-only) and restart FastAPI to generate
          AI drafts. Manual editing and approval remain available.
        </div>
      )}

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
        <p role="status" className="text-sm text-slate-700">Loading question images…</p>
      ) : images.length === 0 ? (
        <div className="rounded-md border border-slate-200 bg-white p-8 text-sm text-slate-700">
          No images are attached to this examination yet. Upload images inside the{' '}
          <Link to={`/faculty/exams/${examId}`} className="font-medium text-blue-800 underline">
            examination editor
          </Link>{' '}
          or extract images from a PDF/DOCX paper.
        </div>
      ) : (
        <div className="space-y-6">
          {images.map((img) => {
            const draft = edits[img.id] ?? {
              alt: '',
              description: '',
              colorStatus: 'unchecked' as ColorSafetyChoice,
              colorNotes: '',
            }
            const isBusy = busyId === img.id

            return (
              <article
                key={img.id}
                className="rounded-md border border-slate-200 bg-white p-6 space-y-5"
              >
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 pb-3">
                  <div>
                    <h2 className="text-lg font-semibold text-slate-900">
                      Question {img.question_number}
                    </h2>
                    <p className="text-xs text-slate-600">{img.question_stem_preview}</p>
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs">
                    <span className="rounded border border-slate-300 bg-slate-50 px-2.5 py-1 font-medium text-slate-900">
                      Source: {img.description_source}
                    </span>
                    <span
                      className={`rounded border px-2.5 py-1 font-semibold ${
                        img.verification_status === 'verified'
                          ? 'border-blue-300 bg-blue-50 text-slate-900'
                          : 'border-amber-400 bg-amber-50 text-slate-900'
                      }`}
                    >
                      Status: {img.verification_status}
                    </span>
                  </div>
                </div>

                <div className="grid gap-6 lg:grid-cols-2">
                  <div className="space-y-3">
                    {img.signed_url ? (
                      <img
                        src={img.signed_url}
                        alt={img.alt_text_short ?? `Question ${img.question_number} image`}
                        className="w-full max-h-80 rounded border border-slate-200 bg-slate-50 object-contain"
                      />
                    ) : (
                      <div className="rounded border border-slate-200 bg-slate-50 p-6 text-xs text-slate-600">
                        Preview unavailable.
                      </div>
                    )}

                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleGenerate(img.id, false)}
                        className="rounded bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:opacity-90 disabled:opacity-60"
                      >
                        {isBusy ? 'Processing…' : 'Generate AI draft'}
                      </button>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleGenerate(img.id, true)}
                        className="rounded border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-900 hover:bg-slate-100 disabled:opacity-60"
                      >
                        Regenerate
                      </button>
                    </div>

                    {img.reviewed_at && (
                      <p className="text-xs text-slate-600">
                        Last reviewed: {new Date(img.reviewed_at).toLocaleString()}
                      </p>
                    )}
                  </div>

                  <div className="space-y-3 text-sm">
                    <div>
                      <label htmlFor={`alt-${img.id}`} className="block font-medium text-slate-900">
                        Short alternative text
                      </label>
                      <input
                        id={`alt-${img.id}`}
                        type="text"
                        value={draft.alt}
                        onChange={(e) => updateEdit(img.id, { alt: e.target.value })}
                        className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
                      />
                    </div>

                    <div>
                      <label htmlFor={`desc-${img.id}`} className="block font-medium text-slate-900">
                        Detailed accessible description
                      </label>
                      <textarea
                        id={`desc-${img.id}`}
                        rows={6}
                        value={draft.description}
                        onChange={(e) =>
                          updateEdit(img.id, { description: e.target.value })
                        }
                        className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
                      />
                    </div>

                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <label htmlFor={`cs-${img.id}`} className="block font-medium text-slate-900">
                          Colour accessibility status
                        </label>
                        <select
                          id={`cs-${img.id}`}
                          value={draft.colorStatus}
                          onChange={(e) =>
                            updateEdit(img.id, {
                              colorStatus: e.target.value as ColorSafetyChoice,
                            })
                          }
                          className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
                        >
                          <option value="unchecked">Unchecked</option>
                          <option value="safe">Safe (not colour-dependent)</option>
                          <option value="possible_issue">Possible issue (review)</option>
                          <option value="confirmed_issue">Confirmed issue (blocks colourblind)</option>
                          <option value="remediated">Remediated (labels/patterns added)</option>
                        </select>
                      </div>
                    </div>

                    <div>
                      <label htmlFor={`cn-${img.id}`} className="block font-medium text-slate-900">
                        Colour accessibility notes &amp; remediation
                      </label>
                      <textarea
                        id={`cn-${img.id}`}
                        rows={2}
                        value={draft.colorNotes}
                        onChange={(e) =>
                          updateEdit(img.id, { colorNotes: e.target.value })
                        }
                        className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-xs text-slate-900"
                      />
                    </div>

                    <div className="flex flex-wrap gap-2 pt-2">
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleReviewAction(img.id, 'approve')}
                        className="rounded bg-slate-900 px-4 py-2 text-xs font-medium text-white hover:opacity-90 disabled:opacity-60"
                      >
                        Approve &amp; verify
                      </button>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleReviewAction(img.id, 'save_draft')}
                        className="rounded border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-900 hover:bg-slate-100 disabled:opacity-60"
                      >
                        Save edits (draft)
                      </button>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void handleReviewAction(img.id, 'reject')}
                        className="rounded border border-amber-400 bg-amber-50 px-3.5 py-2 text-xs font-medium text-slate-900 hover:bg-amber-100 disabled:opacity-60"
                      >
                        Reject
                      </button>
                    </div>
                  </div>
                </div>
              </article>
            )
          })}
        </div>
      )}
    </div>
  )
}
