import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, updateStudentAccessibility } from '../api'
import { useAccessibility } from '../providers/AccessibilityProvider'
import { useAuth } from '../providers/AuthProvider'
import {
  BLINDNESS_OPTIONS,
  CONTRAST_OPTIONS,
  DEFAULT_ACCESSIBILITY,
} from '../types/auth'
import type {
  AccessibilityPreferencesInput,
  BlindnessType,
  ContrastTheme,
} from '../types/auth'

export function AccessibilitySettingsPage() {
  const { session, userDetails, refreshProfile } = useAuth()
  const { setPreviewPreferences } = useAccessibility()

  const [form, setForm] = useState<AccessibilityPreferencesInput>(() => ({
    ...DEFAULT_ACCESSIBILITY,
    ...(userDetails?.accessibility_profile ?? {}),
  }))
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([])
  const [saving, setSaving] = useState(false)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (userDetails?.accessibility_profile) {
      setForm({
        ...DEFAULT_ACCESSIBILITY,
        ...userDetails.accessibility_profile,
      })
    }
  }, [userDetails?.accessibility_profile])

  // Apply live preview while editing, and clear preview on unmount.
  useEffect(() => {
    setPreviewPreferences(form)
    return () => {
      setPreviewPreferences(null)
    }
  }, [form, setPreviewPreferences])

  useEffect(() => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return
    const loadVoices = () => setVoices(window.speechSynthesis.getVoices())
    loadVoices()
    window.speechSynthesis.addEventListener('voiceschanged', loadVoices)
    return () => {
      window.speechSynthesis.removeEventListener('voiceschanged', loadVoices)
    }
  }, [])

  const updateField = <K extends keyof AccessibilityPreferencesInput>(
    key: K,
    value: AccessibilityPreferencesInput[K],
  ) => {
    setForm((prev) => ({ ...prev, [key]: value }))
  }

  const handleTestVoice = () => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
      setError('Your browser does not support built-in speech synthesis.')
      return
    }
    window.speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(
      'Examora accessibility voice check. Your current speech rate and pitch settings are active.',
    )
    utterance.rate = form.speech_rate
    utterance.pitch = form.speech_pitch
    if (form.preferred_voice) {
      const match = voices.find((v) => v.name === form.preferred_voice)
      if (match) utterance.voice = match
    }
    window.speechSynthesis.speak(utterance)
  }

  const handleResetToDefaults = () => {
    setForm({ ...DEFAULT_ACCESSIBILITY })
    setStatusMessage(null)
    setError(null)
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (!session) return
    setSaving(true)
    setStatusMessage(null)
    setError(null)

    try {
      const res = await updateStudentAccessibility(session.access_token, form)
      await refreshProfile()
      setPreviewPreferences(null)
      setStatusMessage(res.message)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Unable to save accessibility preferences.',
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-6 py-10 space-y-8">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">
          Accessibility Preferences
        </h1>
        <p className="mt-2 text-sm text-slate-700">
          Visual changes preview live across the student interface. Click{' '}
          <strong className="font-semibold">Save preferences</strong> to persist
          them to your Examora profile.
        </p>
      </div>

      {statusMessage && (
        <div
          role="status"
          aria-live="polite"
          className="rounded border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-slate-900"
        >
          {statusMessage}
        </div>
      )}
      {error && (
        <div
          role="alert"
          className="rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900"
        >
          {error}
        </div>
      )}

      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-6">
        <fieldset className="rounded-md border border-slate-200 bg-white p-6 space-y-4">
          <legend className="px-1 text-lg font-semibold text-slate-900">
            Visual Display &amp; Reading
          </legend>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="acc-blindness" className="block text-sm font-medium text-slate-900">
                Visual impairment / blindness type
              </label>
              <select
                id="acc-blindness"
                value={form.blindness_type}
                onChange={(e) =>
                  updateField('blindness_type', e.target.value as BlindnessType)
                }
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              >
                {BLINDNESS_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="acc-theme" className="block text-sm font-medium text-slate-900">
                Contrast theme
              </label>
              <select
                id="acc-theme"
                value={form.contrast_theme}
                onChange={(e) =>
                  updateField('contrast_theme', e.target.value as ContrastTheme)
                }
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              >
                {CONTRAST_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="acc-font-scale" className="block text-sm font-medium text-slate-900">
                Font scale: {Math.round(form.font_scale * 100)}%
              </label>
              <input
                id="acc-font-scale"
                type="range"
                min="1"
                max="2.5"
                step="0.05"
                value={form.font_scale}
                onChange={(e) => updateField('font_scale', Number(e.target.value))}
                className="mt-2 w-full"
              />
            </div>

            <div>
              <label htmlFor="acc-line-height" className="block text-sm font-medium text-slate-900">
                Line spacing: {form.line_height.toFixed(2)}
              </label>
              <input
                id="acc-line-height"
                type="range"
                min="1.2"
                max="2.5"
                step="0.05"
                value={form.line_height}
                onChange={(e) => updateField('line_height', Number(e.target.value))}
                className="mt-2 w-full"
              />
            </div>

            <div>
              <label htmlFor="acc-letter-spacing" className="block text-sm font-medium text-slate-900">
                Letter spacing: {form.letter_spacing.toFixed(2)}em
              </label>
              <input
                id="acc-letter-spacing"
                type="range"
                min="0"
                max="0.25"
                step="0.01"
                value={form.letter_spacing}
                onChange={(e) =>
                  updateField('letter_spacing', Number(e.target.value))
                }
                className="mt-2 w-full"
              />
            </div>
          </div>

          <div className="space-y-2 pt-2 text-sm text-slate-900">
            <label className="flex items-center gap-3">
              <input
                type="checkbox"
                checked={form.dyslexia_friendly_font}
                onChange={(e) =>
                  updateField('dyslexia_friendly_font', e.target.checked)
                }
              />
              Use dyslexia-friendly / high-legibility font stack
            </label>
            <label className="flex items-center gap-3">
              <input
                type="checkbox"
                checked={form.avoid_color_diagrams}
                onChange={(e) =>
                  updateField('avoid_color_diagrams', e.target.checked)
                }
              />
              Avoid color-only diagrams (flag during faculty accessibility checks)
            </label>
          </div>
        </fieldset>

        <fieldset className="rounded-md border border-slate-200 bg-white p-6 space-y-4">
          <legend className="px-1 text-lg font-semibold text-slate-900">
            Voice Assistant &amp; Screen-Reader Preferences
          </legend>

          <div className="space-y-2 text-sm text-slate-900">
            <label className="flex items-center gap-3">
              <input
                type="checkbox"
                checked={form.voice_assistant_enabled}
                onChange={(e) =>
                  updateField('voice_assistant_enabled', e.target.checked)
                }
              />
              Enable built-in voice assistant (reader mode)
            </label>
            <label className="flex items-center gap-3">
              <input
                type="checkbox"
                checked={form.screen_reader_mode}
                onChange={(e) =>
                  updateField('screen_reader_mode', e.target.checked)
                }
              />
              OS screen-reader compatibility mode (prevents double speaking with NVDA / TalkBack)
            </label>
            <label className="flex items-center gap-3">
              <input
                type="checkbox"
                checked={form.typing_char_echo}
                onChange={(e) =>
                  updateField('typing_char_echo', e.target.checked)
                }
              />
              Speak each typed character aloud while answering
            </label>
            <label className="flex items-center gap-3">
              <input
                type="checkbox"
                checked={form.auto_describe_images}
                onChange={(e) =>
                  updateField('auto_describe_images', e.target.checked)
                }
              />
              Automatically read verified image descriptions aloud
            </label>
            <label className="flex items-center gap-3">
              <input
                type="checkbox"
                checked={form.auto_read_math}
                onChange={(e) =>
                  updateField('auto_read_math', e.target.checked)
                }
              />
              Automatically read mathematical expressions aloud
            </label>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 pt-2">
            <div>
              <label htmlFor="acc-rate" className="block text-sm font-medium text-slate-900">
                Speech rate: {form.speech_rate.toFixed(2)}x
              </label>
              <input
                id="acc-rate"
                type="range"
                min="0.5"
                max="2"
                step="0.05"
                value={form.speech_rate}
                onChange={(e) => updateField('speech_rate', Number(e.target.value))}
                className="mt-2 w-full"
              />
            </div>

            <div>
              <label htmlFor="acc-pitch" className="block text-sm font-medium text-slate-900">
                Speech pitch: {form.speech_pitch.toFixed(2)}
              </label>
              <input
                id="acc-pitch"
                type="range"
                min="0.5"
                max="2"
                step="0.05"
                value={form.speech_pitch}
                onChange={(e) => updateField('speech_pitch', Number(e.target.value))}
                className="mt-2 w-full"
              />
            </div>

            {voices.length > 0 && (
              <div className="sm:col-span-2">
                <label htmlFor="acc-voice" className="block text-sm font-medium text-slate-900">
                  Preferred voice
                </label>
                <select
                  id="acc-voice"
                  value={form.preferred_voice ?? ''}
                  onChange={(e) =>
                    updateField('preferred_voice', e.target.value || null)
                  }
                  className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
                >
                  <option value="">System default voice</option>
                  {voices.map((v) => (
                    <option key={v.name} value={v.name}>
                      {v.name} ({v.lang})
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={handleTestVoice}
            className="rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100"
          >
            Test voice sample
          </button>
        </fieldset>

        <div className="rounded-md border border-slate-200 bg-white p-6">
          <label htmlFor="acc-notes" className="block text-sm font-medium text-slate-900">
            Additional accessibility notes (optional)
          </label>
          <textarea
            id="acc-notes"
            rows={3}
            value={form.accessibility_notes ?? ''}
            onChange={(e) =>
              updateField('accessibility_notes', e.target.value || null)
            }
            className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
          />
        </div>

        <div className="flex flex-wrap gap-3">
          <button
            type="submit"
            disabled={saving}
            className="rounded bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60"
          >
            {saving ? 'Saving…' : 'Save preferences'}
          </button>
          <button
            type="button"
            onClick={handleResetToDefaults}
            className="rounded border border-slate-300 bg-white px-5 py-2.5 text-sm font-medium text-slate-900 hover:bg-slate-100"
          >
            Reset to defaults
          </button>
        </div>
      </form>
    </div>
  )
}
