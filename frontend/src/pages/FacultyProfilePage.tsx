import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, updateFacultyProfile } from '../api'
import { useAuth } from '../providers/AuthProvider'

export function FacultyProfilePage() {
  const { session, userDetails, refreshProfile } = useAuth()
  const profile = userDetails?.profile
  const faculty = userDetails?.faculty_profile

  const [fullName, setFullName] = useState(profile?.full_name ?? '')
  const [phone, setPhone] = useState(profile?.phone ?? '')
  const [employeeId, setEmployeeId] = useState(faculty?.employee_id ?? '')
  const [department, setDepartment] = useState(faculty?.department ?? '')
  const [designation, setDesignation] = useState(faculty?.designation ?? '')
  const [institution, setInstitution] = useState(faculty?.institution ?? '')
  const [bio, setBio] = useState(faculty?.bio ?? '')

  const [saving, setSaving] = useState(false)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setFullName(profile?.full_name ?? '')
    setPhone(profile?.phone ?? '')
    setEmployeeId(faculty?.employee_id ?? '')
    setDepartment(faculty?.department ?? '')
    setDesignation(faculty?.designation ?? '')
    setInstitution(faculty?.institution ?? '')
    setBio(faculty?.bio ?? '')
  }, [profile, faculty])

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (!session) return
    setError(null)
    setStatusMessage(null)

    if (fullName.trim().length < 2) {
      setError('Full name must be at least 2 characters.')
      return
    }

    setSaving(true)
    try {
      const res = await updateFacultyProfile(session.access_token, {
        full_name: fullName.trim(),
        phone: phone.trim() || null,
        employee_id: employeeId.trim() || null,
        department: department.trim() || null,
        designation: designation.trim() || null,
        institution: institution.trim() || null,
        bio: bio.trim() || null,
      })
      await refreshProfile()
      setStatusMessage(res.message)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Unable to update faculty profile.',
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mx-auto max-w-3xl px-6 py-10 space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Faculty Profile</h1>
          <p className="mt-2 text-sm text-slate-700">
            Manage your personal, academic, and department details.
          </p>
        </div>
        <Link
          to="/faculty/students"
          className="rounded border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100"
        >
          Manage students
        </Link>
      </div>

      <section
        aria-labelledby="faculty-profile-form-heading"
        className="rounded-md border border-slate-200 bg-white p-6"
      >
        <h2 id="faculty-profile-form-heading" className="text-lg font-semibold text-slate-900">
          Personal &amp; Department Details
        </h2>

        {statusMessage && (
          <div
            role="status"
            aria-live="polite"
            className="mt-4 rounded border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-slate-900"
          >
            {statusMessage}
          </div>
        )}
        {error && (
          <div
            role="alert"
            className="mt-4 rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900"
          >
            {error}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} noValidate className="mt-5 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label htmlFor="fp-email" className="block text-sm font-medium text-slate-900">
                Email address (read-only)
              </label>
              <input
                id="fp-email"
                type="email"
                value={profile?.email ?? ''}
                disabled
                className="mt-1 block w-full rounded border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-600"
              />
            </div>
            <div>
              <label htmlFor="fp-name" className="block text-sm font-medium text-slate-900">
                Full name
              </label>
              <input
                id="fp-name"
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="fp-phone" className="block text-sm font-medium text-slate-900">
                Phone number
              </label>
              <input
                id="fp-phone"
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="fp-emp" className="block text-sm font-medium text-slate-900">
                Employee ID
              </label>
              <input
                id="fp-emp"
                type="text"
                value={employeeId}
                onChange={(e) => setEmployeeId(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="fp-dept" className="block text-sm font-medium text-slate-900">
                Department
              </label>
              <input
                id="fp-dept"
                type="text"
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="fp-desig" className="block text-sm font-medium text-slate-900">
                Designation
              </label>
              <input
                id="fp-desig"
                type="text"
                value={designation}
                onChange={(e) => setDesignation(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div>
              <label htmlFor="fp-inst" className="block text-sm font-medium text-slate-900">
                Institution
              </label>
              <input
                id="fp-inst"
                type="text"
                value={institution}
                onChange={(e) => setInstitution(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
            <div className="sm:col-span-2">
              <label htmlFor="fp-bio" className="block text-sm font-medium text-slate-900">
                Faculty details / bio
              </label>
              <textarea
                id="fp-bio"
                rows={4}
                value={bio}
                onChange={(e) => setBio(e.target.value)}
                className="mt-1 block w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-900"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={saving}
            className="rounded bg-slate-900 px-5 py-2.5 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60"
          >
            {saving ? 'Saving…' : 'Save faculty profile'}
          </button>
        </form>
      </section>
    </div>
  )
}
