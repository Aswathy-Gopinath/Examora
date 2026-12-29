import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import {
  ApiError,
  createFacultyCourse,
  createFacultySubject,
  fetchFacultyCourses,
  fetchFacultySubjects,
  fetchManagedStudentDetail,
  fetchManagedStudents,
  provisionStudentAccount,
  resetManagedStudentPassword,
  toggleManagedStudentActive,
} from '../api'
import { StudentDetailPanel } from '../components/faculty/StudentDetailPanel'
import { useAuth } from '../providers/AuthProvider'
import {
  BLINDNESS_OPTIONS,
  CONTRAST_OPTIONS,
  DEFAULT_ACCESSIBILITY,
} from '../types/auth'
import type {
  BlindnessType,
  ContrastTheme,
  CourseItem,
  ManagedStudentItem,
  ProvisionedStudentResponse,
  ResetPasswordResponse,
  StudentDetailResponse,
  SubjectItem,
} from '../types/auth'

export function FacultyStudentsPage() {
  const { session } = useAuth()

  const [courses, setCourses] = useState<CourseItem[]>([])
  const [subjects, setSubjects] = useState<SubjectItem[]>([])
  const [students, setStudents] = useState<ManagedStudentItem[]>([])
  const [listLoading, setListLoading] = useState(true)
  const [listError, setListError] = useState<string | null>(null)

  // Search & filter state
  const [search, setSearch] = useState('')
  const [filterCourseId, setFilterCourseId] = useState('')
  const [filterSemester, setFilterSemester] = useState('')
  const [filterSection, setFilterSection] = useState('')
  const [filterActive, setFilterActive] = useState<'all' | 'active' | 'inactive'>('all')

  // Selected student detail / edit panel
  const [selectedDetail, setSelectedDetail] = useState<StudentDetailResponse | null>(null)
  const [detailMode, setDetailMode] = useState<'view' | 'edit'>('view')
  const [detailLoadingId, setDetailLoadingId] = useState<string | null>(null)

  // Quick course & subject creation
  const [courseCode, setCourseCode] = useState('')
  const [courseName, setCourseName] = useState('')
  const [courseMsg, setCourseMsg] = useState<string | null>(null)
  const [subjectCode, setSubjectCode] = useState('')
  const [subjectName, setSubjectName] = useState('')
  const [subjectCourseId, setSubjectCourseId] = useState('')
  const [subjectMsg, setSubjectMsg] = useState<string | null>(null)

  // Add student form state
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [rollNumber, setRollNumber] = useState('')
  const [courseId, setCourseId] = useState('')
  const [semester, setSemester] = useState('')
  const [section, setSection] = useState('')
  const [selectedSubjectIds, setSelectedSubjectIds] = useState<string[]>([])
  const [blindnessType, setBlindnessType] = useState<BlindnessType>('totally_blind')
  const [contrastTheme, setContrastTheme] = useState<ContrastTheme>('standard')
  const [voiceEnabled, setVoiceEnabled] = useState(true)
  const [screenReaderMode, setScreenReaderMode] = useState(false)
  const [typingEcho, setTypingEcho] = useState(true)
  const [extendedTime, setExtendedTime] = useState('1.0')
  const [accNotes, setAccNotes] = useState('')
  const [creating, setCreating] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  const [credentialResult, setCredentialResult] = useState<
    ProvisionedStudentResponse | ResetPasswordResponse | null
  >(null)
  const [copiedKey, setCopiedKey] = useState<'password' | 'instructions' | null>(null)
  const [actionBusyId, setActionBusyId] = useState<string | null>(null)

  const loadAcademicRefs = useCallback(async () => {
    if (!session) return
    try {
      const [cList, sList] = await Promise.all([
        fetchFacultyCourses(session.access_token),
        fetchFacultySubjects(session.access_token),
      ])
      setCourses(cList)
      setSubjects(sList)
    } catch {
      // Errors surface in main list / actions when backend unavailable.
    }
  }, [session])

  const loadStudents = useCallback(async () => {
    if (!session) return
    setListLoading(true)
    setListError(null)
    try {
      const data = await fetchManagedStudents(session.access_token, {
        search,
        course_id: filterCourseId || undefined,
        semester: filterSemester,
        section: filterSection,
        is_active:
          filterActive === 'all' ? undefined : filterActive === 'active',
      })
      setStudents(data)
    } catch (err) {
      setListError(
        err instanceof ApiError ? err.message : 'Unable to load managed students.',
      )
    } finally {
      setListLoading(false)
    }
  }, [session, search, filterCourseId, filterSemester, filterSection, filterActive])

  useEffect(() => {
    void loadAcademicRefs()
  }, [loadAcademicRefs])

  useEffect(() => {
    const timer = globalThis.setTimeout(() => {
      void loadStudents()
    }, 200)
    return () => globalThis.clearTimeout(timer)
  }, [loadStudents])

  const toggleCreateSubject = (id: string) => {
    setSelectedSubjectIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    )
  }

  const handleCreateCourse = async (event: FormEvent) => {
    event.preventDefault()
    if (!session) return
    setCourseMsg(null)
    if (!courseCode.trim() || !courseName.trim()) {
      setCourseMsg('Enter both course code and name.')
      return
    }
    try {
      await createFacultyCourse(session.access_token, {
        code: courseCode.trim(),
        name: courseName.trim(),
      })
      setCourseCode('')
      setCourseName('')
      setCourseMsg('Course added.')
      await loadAcademicRefs()
    } catch (err) {
      setCourseMsg(err instanceof ApiError ? err.message : 'Unable to create course.')
    }
  }

  const handleCreateSubject = async (event: FormEvent) => {
    event.preventDefault()
    if (!session) return
    setSubjectMsg(null)
    if (!subjectCode.trim() || !subjectName.trim()) {
      setSubjectMsg('Enter both subject code and name.')
      return
    }
    try {
      await createFacultySubject(session.access_token, {
        code: subjectCode.trim(),
        name: subjectName.trim(),
        course_id: subjectCourseId || null,
      })
      setSubjectCode('')
      setSubjectName('')
      setSubjectCourseId('')
      setSubjectMsg('Subject added.')
      await loadAcademicRefs()
    } catch (err) {
      setSubjectMsg(err instanceof ApiError ? err.message : 'Unable to create subject.')
    }
  }

  const handleProvision = async (event: FormEvent) => {
    event.preventDefault()
    if (!session) return
    setFormError(null)
    setCredentialResult(null)
    setCopiedKey(null)

    if (fullName.trim().length < 2) {
      setFormError('Enter the student full name (at least 2 characters).')
      return
    }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) {
      setFormError('Enter a valid student email address.')
      return
    }
    if (!rollNumber.trim()) {
      setFormError('Enter the student roll number.')
      return
    }
    const multiplier = Number(extendedTime)
    if (Number.isNaN(multiplier) || multiplier < 1 || multiplier > 3) {
      setFormError('Extended time multiplier must be between 1.0 and 3.0.')
      return
    }

    setCreating(true)
    try {
      const result = await provisionStudentAccount(session.access_token, {
        full_name: fullName.trim(),
        email: email.trim().toLowerCase(),
        phone: phone.trim() || null,
        roll_number: rollNumber.trim(),
        course_id: courseId || null,
        semester: semester.trim() || null,
        section: section.trim() || null,
        subject_ids: selectedSubjectIds,
        extended_time_multiplier: multiplier,
        accessibility: {
          ...DEFAULT_ACCESSIBILITY,
          blindness_type: blindnessType,
          contrast_theme: contrastTheme,
          voice_assistant_enabled: voiceEnabled,
          screen_reader_mode: screenReaderMode,
          typing_char_echo: typingEcho,
          avoid_color_diagrams:
            blindnessType.includes('colorblind') || blindnessType === 'achromatopsia',
          accessibility_notes: accNotes.trim() || null,
        },
      })
      setCredentialResult(result)
      setFullName('')
      setEmail('')
      setPhone('')
      setRollNumber('')
      setCourseId('')
      setSemester('')
      setSection('')
      setSelectedSubjectIds([])
      setExtendedTime('1.0')
      setAccNotes('')
      await loadStudents()
    } catch (err) {
      setFormError(
        err instanceof ApiError ? err.message : 'Unable to create student account.',
      )
    } finally {
      setCreating(false)
    }
  }

  const openStudentPanel = async (studentId: string, mode: 'view' | 'edit') => {
    if (!session) return
    setDetailLoadingId(studentId)
    setListError(null)
    try {
      const detail = await fetchManagedStudentDetail(session.access_token, studentId)
      setSelectedDetail(detail)
      setDetailMode(mode)
    } catch (err) {
      setListError(
        err instanceof ApiError ? err.message : 'Unable to load student profile.',
      )
    } finally {
      setDetailLoadingId(null)
    }
  }

  const handleResetPassword = async (studentId: string) => {
    if (!session) return
    setActionBusyId(studentId)
    setCredentialResult(null)
    setCopiedKey(null)
    setListError(null)
    try {
      const res = await resetManagedStudentPassword(session.access_token, studentId)
      setCredentialResult(res)
      await loadStudents()
    } catch (err) {
      setListError(
        err instanceof ApiError ? err.message : 'Unable to reset student password.',
      )
    } finally {
      setActionBusyId(null)
    }
  }

  const handleToggleActive = async (studentId: string) => {
    if (!session) return
    setActionBusyId(studentId)
    setListError(null)
    try {
      await toggleManagedStudentActive(session.access_token, studentId)
      await loadStudents()
      if (selectedDetail?.id === studentId) {
        const refreshed = await fetchManagedStudentDetail(session.access_token, studentId)
        setSelectedDetail(refreshed)
      }
    } catch (err) {
      setListError(
        err instanceof ApiError ? err.message : 'Unable to update student status.',
      )
    } finally {
      setActionBusyId(null)
    }
  }

  const handleCopy = async (text: string, key: 'password' | 'instructions') => {
    try {
      await navigator.clipboard.writeText(text)
      setCopiedKey(key)
    } catch {
      setCopiedKey(null)
    }
  }

  const clearFilters = () => {
    setSearch('')
    setFilterCourseId('')
    setFilterSemester('')
    setFilterSection('')
    setFilterActive('all')
  }

  return (
    <div className="mx-auto max-w-5xl px-6 py-10 space-y-8">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">Student Management</h1>
        <p className="mt-2 text-sm text-slate-700">
          Create student accounts, assign classes and subjects, search and filter
          students linked to you, inspect accessibility requirements, and manage
          account access securely.
        </p>
      </div>

      {credentialResult && (
        <div
          role="status"
          aria-live="polite"
          className="rounded-md border border-blue-300 bg-blue-50 p-5 text-sm text-slate-900 space-y-3"
        >
          <p className="font-semibold">One-time student credentials generated</p>
          <p>{credentialResult.message}</p>
          <div className="flex flex-wrap items-center gap-3">
            <code className="rounded border border-slate-300 bg-white px-3 py-1.5 font-mono text-base text-slate-900">
              {credentialResult.temporary_password}
            </code>
            <button
              type="button"
              onClick={() =>
                void handleCopy(credentialResult.temporary_password, 'password')
              }
              className="rounded border border-slate-300 bg-white px-3 py-1.5 font-medium text-slate-900 hover:bg-slate-100"
            >
              {copiedKey === 'password' ? 'Password copied' : 'Copy password'}
            </button>
            {'setup_instructions' in credentialResult && (
              <button
                type="button"
                onClick={() =>
                  void handleCopy(
                    credentialResult.setup_instructions,
                    'instructions',
                  )
                }
                className="rounded border border-slate-300 bg-white px-3 py-1.5 font-medium text-slate-900 hover:bg-slate-100"
              >
                {copiedKey === 'instructions'
                  ? 'Instructions copied'
                  : 'Copy setup instructions'}
              </button>
            )}
          </div>
          {'setup_instructions' in credentialResult && (
            <pre className="overflow-x-auto rounded border border-slate-200 bg-white p-3 text-xs text-slate-800 whitespace-pre-wrap">
              {credentialResult.setup_instructions}
            </pre>
          )}
        </div>
      )}

      {selectedDetail && session && (
        <StudentDetailPanel
          accessToken={session.access_token}
          student={selectedDetail}
          mode={detailMode}
          courses={courses}
          subjects={subjects}
          onModeChange={setDetailMode}
          onClose={() => setSelectedDetail(null)}
          onSaved={async (updated) => {
            setSelectedDetail(updated)
            await loadStudents()
          }}
        />
      )}

      <details className="rounded-md border border-slate-200 bg-white p-5">
        <summary className="cursor-pointer text-base font-semibold text-slate-900">
          Classes, Courses &amp; Subjects Setup ({courses.length} courses, {subjects.length} subjects)
        </summary>
        <div className="mt-4 grid gap-6 md:grid-cols-2">
          <form onSubmit={(e) => void handleCreateCourse(e)} className="space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">Add Course / Class</h3>
            <div className="grid gap-2 sm:grid-cols-2">
              <div>
                <label htmlFor="new-course-code" className="block text-xs font-medium text-slate-700">
                  Course code
                </label>
                <input
                  id="new-course-code"
                  type="text"
                  value={courseCode}
                  onChange={(e) => setCourseCode(e.target.value)}
                  placeholder="BTCS-6"
                  className="mt-1 block w-full rounded border border-slate-300 px-3 py-1.5 text-sm text-slate-900"
                />
              </div>
              <div>
                <label htmlFor="new-course-name" className="block text-xs font-medium text-slate-700">
                  Course name
                </label>
                <input
                  id="new-course-name"
                  type="text"
                  value={courseName}
                  onChange={(e) => setCourseName(e.target.value)}
                  placeholder="B.Tech CS Sem 6"
                  className="mt-1 block w-full rounded border border-slate-300 px-3 py-1.5 text-sm text-slate-900"
                />
              </div>
            </div>
            <button
              type="submit"
              className="rounded border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm font-medium text-slate-900 hover:bg-slate-100"
            >
              Add course
            </button>
            {courseMsg && (
              <p role="status" className="text-xs text-slate-700">
                {courseMsg}
              </p>
            )}
          </form>

          <form onSubmit={(e) => void handleCreateSubject(e)} className="space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">Add Subject</h3>
            <div className="grid gap-2 sm:grid-cols-2">
              <div>
                <label htmlFor="new-sub-code" className="block text-xs font-medium text-slate-700">
                  Subject code
                </label>
                <input
                  id="new-sub-code"
                  type="text"
                  value={subjectCode}
                  onChange={(e) => setSubjectCode(e.target.value)}
                  placeholder="CS301"
                  className="mt-1 block w-full rounded border border-slate-300 px-3 py-1.5 text-sm text-slate-900"
                />
              </div>
              <div>
                <label htmlFor="new-sub-name" className="block text-xs font-medium text-slate-700">
                  Subject name
                </label>
                <input
                  id="new-sub-name"
                  type="text"
                  value={subjectName}
                  onChange={(e) => setSubjectName(e.target.value)}
                  placeholder="Operating Systems"
                  className="mt-1 block w-full rounded border border-slate-300 px-3 py-1.5 text-sm text-slate-900"
                />
              </div>
              <div className="sm:col-span-2">
                <label htmlFor="new-sub-course" className="block text-xs font-medium text-slate-700">
                  Course (optional)
                </label>
                <select
                  id="new-sub-course"
                  value={subjectCourseId}
                  onChange={(e) => setSubjectCourseId(e.target.value)}
                  className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900"
                >
                  <option value="">No specific course</option>
                  {courses.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.code})
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <button
              type="submit"
              className="rounded border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm font-medium text-slate-900 hover:bg-slate-100"
            >
              Add subject
            </button>
            {subjectMsg && (
              <p role="status" className="text-xs text-slate-700">
                {subjectMsg}
              </p>
            )}
          </form>
        </div>
      </details>

      <section
        aria-labelledby="provision-student-heading"
        className="rounded-md border border-slate-200 bg-white p-6"
      >
        <h2 id="provision-student-heading" className="text-lg font-semibold text-slate-900">
          Add Student
        </h2>

        {formError && (
          <div
            role="alert"
            className="mt-4 rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900"
          >
            {formError}
          </div>
        )}

        <form onSubmit={(e) => void handleProvision(e)} noValidate className="mt-5 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div>
              <label htmlFor="prov-name" className="block text-sm font-medium text-slate-900">
                Full name (required)
              </label>
              <input
                id="prov-name"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="prov-email" className="block text-sm font-medium text-slate-900">
                Email address (required)
              </label>
              <input
                id="prov-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="prov-phone" className="block text-sm font-medium text-slate-900">
                Phone (optional)
              </label>
              <input
                id="prov-phone"
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="prov-roll" className="block text-sm font-medium text-slate-900">
                Roll number (required)
              </label>
              <input
                id="prov-roll"
                type="text"
                required
                value={rollNumber}
                onChange={(e) => setRollNumber(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="prov-course" className="block text-sm font-medium text-slate-900">
                Course / Class
              </label>
              <select
                id="prov-course"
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
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label htmlFor="prov-sem" className="block text-sm font-medium text-slate-900">
                  Semester
                </label>
                <input
                  id="prov-sem"
                  type="text"
                  value={semester}
                  onChange={(e) => setSemester(e.target.value)}
                  className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
                />
              </div>
              <div>
                <label htmlFor="prov-sec" className="block text-sm font-medium text-slate-900">
                  Section
                </label>
                <input
                  id="prov-sec"
                  type="text"
                  value={section}
                  onChange={(e) => setSection(e.target.value)}
                  className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
                />
              </div>
            </div>
            <div>
              <label htmlFor="prov-time" className="block text-sm font-medium text-slate-900">
                Extended time multiplier
              </label>
              <input
                id="prov-time"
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
              <label htmlFor="prov-blindness" className="block text-sm font-medium text-slate-900">
                Visual impairment / blindness type
              </label>
              <select
                id="prov-blindness"
                value={blindnessType}
                onChange={(e) => setBlindnessType(e.target.value as BlindnessType)}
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
              <label htmlFor="prov-contrast" className="block text-sm font-medium text-slate-900">
                Contrast theme
              </label>
              <select
                id="prov-contrast"
                value={contrastTheme}
                onChange={(e) => setContrastTheme(e.target.value as ContrastTheme)}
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
                Enroll in subjects (optional)
              </legend>
              <div className="flex flex-wrap gap-4 text-sm text-slate-900">
                {subjects.map((sub) => (
                  <label key={sub.id} className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={selectedSubjectIds.includes(sub.id)}
                      onChange={() => toggleCreateSubject(sub.id)}
                    />
                    {sub.name} ({sub.code})
                  </label>
                ))}
              </div>
            </fieldset>
          )}

          <div className="flex flex-wrap gap-6 pt-1 text-sm text-slate-900">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={voiceEnabled}
                onChange={(e) => setVoiceEnabled(e.target.checked)}
              />
              Voice assistant (reader mode)
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={screenReaderMode}
                onChange={(e) => setScreenReaderMode(e.target.checked)}
              />
              OS screen-reader mode
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={typingEcho}
                onChange={(e) => setTypingEcho(e.target.checked)}
              />
              Typing character echo
            </label>
          </div>

          <div>
            <label htmlFor="prov-notes" className="block text-sm font-medium text-slate-900">
              Accessibility notes (optional)
            </label>
            <textarea
              id="prov-notes"
              rows={2}
              value={accNotes}
              onChange={(e) => setAccNotes(e.target.value)}
              className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
            />
          </div>

          <button
            type="submit"
            disabled={creating}
            className="rounded bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60"
          >
            {creating ? 'Creating student…' : 'Create student account'}
          </button>
        </form>
      </section>

      <section
        aria-labelledby="managed-students-heading"
        className="rounded-md border border-slate-200 bg-white p-6 space-y-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h2 id="managed-students-heading" className="text-lg font-semibold text-slate-900">
            Managed Students ({students.length})
          </h2>
          <button
            type="button"
            onClick={() => void loadStudents()}
            disabled={listLoading}
            className="rounded border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm font-medium text-slate-900 hover:bg-slate-100 disabled:opacity-60"
          >
            Refresh
          </button>
        </div>

        <fieldset className="rounded border border-slate-200 bg-slate-50 p-4">
          <legend className="px-1 text-sm font-medium text-slate-900">
            Search &amp; Filter Students
          </legend>
          <div className="mt-1 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div className="lg:col-span-2">
              <label htmlFor="flt-search" className="block text-xs font-medium text-slate-700">
                Name, roll number, or email
              </label>
              <input
                id="flt-search"
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search students…"
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="flt-course" className="block text-xs font-medium text-slate-700">
                Course
              </label>
              <select
                id="flt-course"
                value={filterCourseId}
                onChange={(e) => setFilterCourseId(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900"
              >
                <option value="">All courses</option>
                {courses.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label htmlFor="flt-sem" className="block text-xs font-medium text-slate-700">
                  Semester
                </label>
                <input
                  id="flt-sem"
                  type="text"
                  value={filterSemester}
                  onChange={(e) => setFilterSemester(e.target.value)}
                  className="mt-1 block w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900"
                />
              </div>
              <div>
                <label htmlFor="flt-sec" className="block text-xs font-medium text-slate-700">
                  Section
                </label>
                <input
                  id="flt-sec"
                  type="text"
                  value={filterSection}
                  onChange={(e) => setFilterSection(e.target.value)}
                  className="mt-1 block w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900"
                />
              </div>
            </div>
            <div>
              <label htmlFor="flt-status" className="block text-xs font-medium text-slate-700">
                Status
              </label>
              <select
                id="flt-status"
                value={filterActive}
                onChange={(e) =>
                  setFilterActive(e.target.value as 'all' | 'active' | 'inactive')
                }
                className="mt-1 block w-full rounded border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900"
              >
                <option value="all">All</option>
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
            </div>
          </div>
          <button
            type="button"
            onClick={clearFilters}
            className="mt-3 text-xs font-medium text-blue-800 underline underline-offset-2 hover:text-blue-950"
          >
            Clear filters
          </button>
        </fieldset>

        {listError && (
          <div
            role="alert"
            className="rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900"
          >
            {listError}
          </div>
        )}

        {listLoading ? (
          <p role="status" className="text-sm text-slate-700">
            Loading students…
          </p>
        ) : students.length === 0 ? (
          <p className="text-sm text-slate-700">
            No matching students found. Adjust your filters or add a student above.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-slate-700">
                  <th className="py-2 pr-4 font-semibold">Student</th>
                  <th className="py-2 pr-4 font-semibold">Roll No.</th>
                  <th className="py-2 pr-4 font-semibold">Course / Sem / Sec</th>
                  <th className="py-2 pr-4 font-semibold">Accessibility</th>
                  <th className="py-2 pr-4 font-semibold">Status</th>
                  <th className="py-2 font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody>
                {students.map((s) => (
                  <tr key={s.id} className="border-b border-slate-100 align-top">
                    <td className="py-3 pr-4">
                      <div className="font-medium text-slate-900">{s.full_name}</div>
                      <div className="text-xs text-slate-600">{s.email}</div>
                    </td>
                    <td className="py-3 pr-4 text-slate-900">{s.roll_number ?? '—'}</td>
                    <td className="py-3 pr-4 text-slate-700">
                      <div>{s.course_name ?? '—'}</div>
                      <div className="text-xs text-slate-600">
                        {[s.semester ? `Sem ${s.semester}` : null, s.section ? `Sec ${s.section}` : null]
                          .filter(Boolean)
                          .join(' · ') || '—'}
                      </div>
                    </td>
                    <td className="py-3 pr-4 text-slate-700">
                      <div>{s.blindness_type?.replaceAll('_', ' ') ?? 'none'}</div>
                      <div className="text-xs text-slate-600">
                        {[
                          s.voice_assistant_enabled ? 'Voice' : null,
                          s.avoid_color_diagrams ? 'No color diagrams' : null,
                        ]
                          .filter(Boolean)
                          .join(' · ')}
                      </div>
                    </td>
                    <td className="py-3 pr-4 text-slate-900">
                      {s.is_active ? 'Active' : 'Inactive'}
                      {s.must_change_password ? (
                        <div className="text-xs text-slate-600">Temp password</div>
                      ) : null}
                    </td>
                    <td className="py-3">
                      <div className="flex flex-wrap gap-1.5">
                        <button
                          type="button"
                          disabled={detailLoadingId === s.id}
                          onClick={() => void openStudentPanel(s.id, 'view')}
                          className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-900 hover:bg-slate-100 disabled:opacity-60"
                        >
                          View
                        </button>
                        <button
                          type="button"
                          disabled={detailLoadingId === s.id}
                          onClick={() => void openStudentPanel(s.id, 'edit')}
                          className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-900 hover:bg-slate-100 disabled:opacity-60"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          disabled={actionBusyId === s.id}
                          onClick={() => void handleResetPassword(s.id)}
                          className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-900 hover:bg-slate-100 disabled:opacity-60"
                        >
                          Reset PW
                        </button>
                        <button
                          type="button"
                          disabled={actionBusyId === s.id}
                          onClick={() => void handleToggleActive(s.id)}
                          className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-900 hover:bg-slate-100 disabled:opacity-60"
                        >
                          {s.is_active ? 'Deactivate' : 'Activate'}
                        </button>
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
