import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, updateManagedStudent } from '../../api'
import {
  BLINDNESS_OPTIONS,
  CONTRAST_OPTIONS,
  DEFAULT_ACCESSIBILITY,
} from '../../types/auth'
import type {
  AccessibilityPreferencesInput,
  BlindnessType,
  ContrastTheme,
  CourseItem,
  StudentDetailResponse,
  SubjectItem,
} from '../../types/auth'

interface StudentDetailPanelProps {
  accessToken: string
  student: StudentDetailResponse
  mode: 'view' | 'edit'
  courses: CourseItem[]
  subjects: SubjectItem[]
  onModeChange: (mode: 'view' | 'edit') => void
  onClose: () => void
  onSaved: (updated: StudentDetailResponse) => Promise<void>
}

export function StudentDetailPanel({
  accessToken,
  student,
  mode,
  courses,
  subjects,
  onModeChange,
  onClose,
  onSaved,
}: StudentDetailPanelProps) {
  const [fullName, setFullName] = useState(student.full_name)
  const [phone, setPhone] = useState(student.phone ?? '')
  const [rollNumber, setRollNumber] = useState(student.roll_number ?? '')
  const [courseId, setCourseId] = useState(student.course_id ?? '')
  const [semester, setSemester] = useState(student.semester ?? '')
  const [section, setSection] = useState(student.section ?? '')
  const [extendedTime, setExtendedTime] = useState(
    String(student.extended_time_multiplier ?? 1.0),
  )
  const [selectedSubjectIds, setSelectedSubjectIds] = useState<string[]>(
    student.subjects.map((s) => s.id),
  )
  const [accessibility, setAccessibility] =
    useState<AccessibilityPreferencesInput>({
      ...DEFAULT_ACCESSIBILITY,
      ...(student.accessibility ?? {}),
    })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)

  useEffect(() => {
    setFullName(student.full_name)
    setPhone(student.phone ?? '')
    setRollNumber(student.roll_number ?? '')
    setCourseId(student.course_id ?? '')
    setSemester(student.semester ?? '')
    setSection(student.section ?? '')
    setExtendedTime(String(student.extended_time_multiplier ?? 1.0))
    setSelectedSubjectIds(student.subjects.map((s) => s.id))
    setAccessibility({
      ...DEFAULT_ACCESSIBILITY,
      ...(student.accessibility ?? {}),
    })
    setError(null)
    setStatusMessage(null)
  }, [student])

  const toggleSubject = (subjectId: string) => {
    setSelectedSubjectIds((prev) =>
      prev.includes(subjectId)
        ? prev.filter((id) => id !== subjectId)
        : [...prev, subjectId],
    )
  }

  const handleSave = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)
    setStatusMessage(null)

    if (fullName.trim().length < 2) {
      setError('Full name must be at least 2 characters.')
      return
    }
    if (!rollNumber.trim()) {
      setError('Roll number is required.')
      return
    }
    const mult = Number(extendedTime)
    if (Number.isNaN(mult) || mult < 1 || mult > 3) {
      setError('Extended time multiplier must be between 1.0 and 3.0.')
      return
    }

    setSaving(true)
    try {
      const updated = await updateManagedStudent(accessToken, student.id, {
        full_name: fullName.trim(),
        phone: phone.trim() || null,
        roll_number: rollNumber.trim(),
        course_id: courseId || null,
        semester: semester.trim() || null,
        section: section.trim() || null,
        extended_time_multiplier: mult,
        subject_ids: selectedSubjectIds,
        accessibility,
      })
      setStatusMessage('Student profile updated successfully.')
      await onSaved(updated)
      onModeChange('view')
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Unable to update student.',
      )
    } finally {
      setSaving(false)
    }
  }

  const acc = student.accessibility

  return (
    <section
      aria-labelledby="student-detail-heading"
      className="rounded-md border border-slate-300 bg-white p-6 space-y-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4">
        <div>
          <h2 id="student-detail-heading" className="text-xl font-semibold text-slate-900">
            {mode === 'edit' ? `Edit Student: ${student.full_name}` : student.full_name}
          </h2>
          <p className="text-sm text-slate-600">
            {student.email} &middot; Roll No.: {student.roll_number ?? '—'}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {mode === 'view' ? (
            <button
              type="button"
              onClick={() => onModeChange('edit')}
              className="rounded bg-slate-900 px-3.5 py-1.5 text-sm font-medium text-white hover:opacity-90"
            >
              Edit student
            </button>
          ) : (
            <button
              type="button"
              onClick={() => onModeChange('view')}
              className="rounded border border-slate-300 bg-white px-3.5 py-1.5 text-sm font-medium text-slate-900 hover:bg-slate-100"
            >
              Cancel edit
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            className="rounded border border-slate-300 bg-white px-3.5 py-1.5 text-sm font-medium text-slate-900 hover:bg-slate-100"
          >
            Close
          </button>
        </div>
      </div>

      {statusMessage && (
        <div
          role="status"
          aria-live="polite"
          className="rounded border border-blue-200 bg-blue-50 px-4 py-2.5 text-sm text-slate-900"
        >
          {statusMessage}
        </div>
      )}
      {error && (
        <div
          role="alert"
          className="rounded border border-amber-400 bg-amber-50 px-4 py-2.5 text-sm text-slate-900"
        >
          {error}
        </div>
      )}

      {mode === 'view' ? (
        <div className="space-y-6 text-sm">
          <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <dt className="text-slate-600">Status</dt>
              <dd className="font-medium text-slate-900">
                {student.is_active ? 'Active' : 'Inactive'}
                {student.must_change_password ? ' (password change required)' : ''}
              </dd>
            </div>
            <div>
              <dt className="text-slate-600">Phone</dt>
              <dd className="font-medium text-slate-900">{student.phone ?? 'Not provided'}</dd>
            </div>
            <div>
              <dt className="text-slate-600">Course / Class</dt>
              <dd className="font-medium text-slate-900">
                {student.course_name
                  ? `${student.course_name}${student.course_code ? ` (${student.course_code})` : ''}`
                  : 'Not assigned'}
              </dd>
            </div>
            <div>
              <dt className="text-slate-600">Semester / Section</dt>
              <dd className="font-medium text-slate-900">
                {[student.semester, student.section].filter(Boolean).join(' / ') || 'Not set'}
              </dd>
            </div>
            <div>
              <dt className="text-slate-600">Extended time multiplier</dt>
              <dd className="font-medium text-slate-900">{student.extended_time_multiplier}x</dd>
            </div>
            <div>
              <dt className="text-slate-600">Link type</dt>
              <dd className="font-medium text-slate-900">
                {student.relationship_type ?? 'linked'}
              </dd>
            </div>
            <div className="sm:col-span-2 lg:col-span-3">
              <dt className="text-slate-600">Assigned subjects</dt>
              <dd className="font-medium text-slate-900">
                {student.subjects.length
                  ? student.subjects.map((s) => `${s.name} (${s.code})`).join(', ')
                  : 'No subjects assigned yet'}
              </dd>
            </div>
          </dl>

          <div className="border-t border-slate-200 pt-4">
            <h3 className="text-base font-semibold text-slate-900">
              Accessibility Requirements
            </h3>
            <dl className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <div>
                <dt className="text-slate-600">Visual profile</dt>
                <dd className="font-medium text-slate-900">
                  {acc?.blindness_type?.replaceAll('_', ' ') ?? 'none'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-600">Contrast theme</dt>
                <dd className="font-medium text-slate-900">
                  {acc?.contrast_theme?.replaceAll('_', ' ') ?? 'standard'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-600">Font scale / line height</dt>
                <dd className="font-medium text-slate-900">
                  {Math.round((acc?.font_scale ?? 1) * 100)}% / {acc?.line_height ?? 1.5}
                </dd>
              </div>
              <div>
                <dt className="text-slate-600">Voice assistant</dt>
                <dd className="font-medium text-slate-900">
                  {acc?.voice_assistant_enabled ? 'Enabled' : 'Disabled'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-600">OS screen-reader mode</dt>
                <dd className="font-medium text-slate-900">
                  {acc?.screen_reader_mode ? 'Enabled' : 'Disabled'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-600">Typing character echo</dt>
                <dd className="font-medium text-slate-900">
                  {acc?.typing_char_echo ? 'Enabled' : 'Disabled'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-600">Auto image / math readout</dt>
                <dd className="font-medium text-slate-900">
                  {acc?.auto_describe_images ? 'Images on' : 'Images off'} &middot;{' '}
                  {acc?.auto_read_math ? 'Math on' : 'Math off'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-600">Avoid color-only diagrams</dt>
                <dd className="font-medium text-slate-900">
                  {acc?.avoid_color_diagrams ? 'Yes' : 'No'}
                </dd>
              </div>
              <div>
                <dt className="text-slate-600">Dyslexia-friendly font</dt>
                <dd className="font-medium text-slate-900">
                  {acc?.dyslexia_friendly_font ? 'Yes' : 'No'}
                </dd>
              </div>
              {acc?.accessibility_notes && (
                <div className="sm:col-span-2 lg:col-span-3">
                  <dt className="text-slate-600">Notes</dt>
                  <dd className="font-medium text-slate-900">{acc.accessibility_notes}</dd>
                </div>
              )}
            </dl>
          </div>
        </div>
      ) : (
        <form onSubmit={(e) => void handleSave(e)} noValidate className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <label htmlFor="edit-name" className="block text-sm font-medium text-slate-900">
                Full name
              </label>
              <input
                id="edit-name"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="edit-phone" className="block text-sm font-medium text-slate-900">
                Phone
              </label>
              <input
                id="edit-phone"
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="edit-roll" className="block text-sm font-medium text-slate-900">
                Roll number
              </label>
              <input
                id="edit-roll"
                type="text"
                required
                value={rollNumber}
                onChange={(e) => setRollNumber(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="edit-course" className="block text-sm font-medium text-slate-900">
                Course / Class
              </label>
              <select
                id="edit-course"
                value={courseId}
                onChange={(e) => setCourseId(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              >
                <option value="">Not assigned</option>
                {courses.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.code})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="edit-sem" className="block text-sm font-medium text-slate-900">
                Semester
              </label>
              <input
                id="edit-sem"
                type="text"
                value={semester}
                onChange={(e) => setSemester(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="edit-sec" className="block text-sm font-medium text-slate-900">
                Section
              </label>
              <input
                id="edit-sec"
                type="text"
                value={section}
                onChange={(e) => setSection(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="edit-time" className="block text-sm font-medium text-slate-900">
                Extended time multiplier
              </label>
              <input
                id="edit-time"
                type="number"
                step="0.25"
                min="1"
                max="3"
                value={extendedTime}
                onChange={(e) => setExtendedTime(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="edit-blindness" className="block text-sm font-medium text-slate-900">
                Visual profile
              </label>
              <select
                id="edit-blindness"
                value={accessibility.blindness_type}
                onChange={(e) =>
                  setAccessibility((prev) => ({
                    ...prev,
                    blindness_type: e.target.value as BlindnessType,
                  }))
                }
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              >
                {BLINDNESS_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="edit-contrast" className="block text-sm font-medium text-slate-900">
                Contrast theme
              </label>
              <select
                id="edit-contrast"
                value={accessibility.contrast_theme}
                onChange={(e) =>
                  setAccessibility((prev) => ({
                    ...prev,
                    contrast_theme: e.target.value as ContrastTheme,
                  }))
                }
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              >
                {CONTRAST_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {subjects.length > 0 && (
            <fieldset className="space-y-2">
              <legend className="text-sm font-medium text-slate-900">
                Assigned subjects
              </legend>
              <div className="flex flex-wrap gap-4 text-sm text-slate-900">
                {subjects.map((sub) => (
                  <label key={sub.id} className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={selectedSubjectIds.includes(sub.id)}
                      onChange={() => toggleSubject(sub.id)}
                    />
                    {sub.name} ({sub.code})
                  </label>
                ))}
              </div>
            </fieldset>
          )}

          <div className="flex flex-wrap gap-5 text-sm text-slate-900">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={accessibility.voice_assistant_enabled}
                onChange={(e) =>
                  setAccessibility((prev) => ({
                    ...prev,
                    voice_assistant_enabled: e.target.checked,
                  }))
                }
              />
              Voice assistant
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={accessibility.screen_reader_mode}
                onChange={(e) =>
                  setAccessibility((prev) => ({
                    ...prev,
                    screen_reader_mode: e.target.checked,
                  }))
                }
              />
              Screen-reader mode
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={accessibility.typing_char_echo}
                onChange={(e) =>
                  setAccessibility((prev) => ({
                    ...prev,
                    typing_char_echo: e.target.checked,
                  }))
                }
              />
              Typing char echo
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={accessibility.avoid_color_diagrams}
                onChange={(e) =>
                  setAccessibility((prev) => ({
                    ...prev,
                    avoid_color_diagrams: e.target.checked,
                  }))
                }
              />
              Avoid color-only diagrams
            </label>
          </div>

          <div>
            <label htmlFor="edit-notes" className="block text-sm font-medium text-slate-900">
              Accessibility notes
            </label>
            <textarea
              id="edit-notes"
              rows={2}
              value={accessibility.accessibility_notes ?? ''}
              onChange={(e) =>
                setAccessibility((prev) => ({
                  ...prev,
                  accessibility_notes: e.target.value || null,
                }))
              }
              className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
            />
          </div>

          <button
            type="submit"
            disabled={saving}
            className="rounded bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60"
          >
            {saving ? 'Saving changes…' : 'Save changes'}
          </button>
        </form>
      )}
    </section>
  )
}
