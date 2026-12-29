import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { ApiError, registerAccount } from '../api'
import { getDashboardPathForRole, useAuth } from '../providers/AuthProvider'
import {
  BLINDNESS_OPTIONS,
  CONTRAST_OPTIONS,
  DEFAULT_ACCESSIBILITY,
} from '../types/auth'
import type {
  BlindnessType,
  ContrastTheme,
  SelfRegisterRole,
} from '../types/auth'

export function RegisterPage() {
  const { userDetails, loading } = useAuth()
  const navigate = useNavigate()

  const [role, setRole] = useState<SelfRegisterRole>('faculty')
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')

  // Faculty fields
  const [employeeId, setEmployeeId] = useState('')
  const [department, setDepartment] = useState('')
  const [designation, setDesignation] = useState('')
  const [institution, setInstitution] = useState('')
  const [bio, setBio] = useState('')

  // Student fields
  const [rollNumber, setRollNumber] = useState('')
  const [semester, setSemester] = useState('')
  const [section, setSection] = useState('')
  const [blindnessType, setBlindnessType] = useState<BlindnessType>('none')
  const [contrastTheme, setContrastTheme] = useState<ContrastTheme>('standard')
  const [voiceAssistantEnabled, setVoiceAssistantEnabled] = useState(false)
  const [typingCharEcho, setTypingCharEcho] = useState(true)

  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})

  if (!loading && userDetails) {
    return (
      <Navigate to={getDashboardPathForRole(userDetails.profile.role)} replace />
    )
  }

  const validate = (): boolean => {
    const errors: Record<string, string> = {}

    if (fullName.trim().length < 2) {
      errors.fullName = 'Full name must be at least 2 characters.'
    }
    if (!email.trim() || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) {
      errors.email = 'Enter a valid email address.'
    }
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      errors.password = 'Use at least 8 characters with at least one letter and one number.'
    }
    if (password !== confirmPassword) {
      errors.confirmPassword = 'Passwords do not match.'
    }
    if (role === 'student' && !rollNumber.trim()) {
      errors.rollNumber = 'Roll number is required for student registration.'
    }

    setFieldErrors(errors)
    return Object.keys(errors).length === 0
  }

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)
    if (!validate()) return

    setSubmitting(true)
    try {
      await registerAccount({
        role,
        full_name: fullName.trim(),
        email: email.trim().toLowerCase(),
        password,
        phone: phone.trim() || null,
        ...(role === 'faculty'
          ? {
              employee_id: employeeId.trim() || null,
              department: department.trim() || null,
              designation: designation.trim() || null,
              institution: institution.trim() || null,
              bio: bio.trim() || null,
            }
          : {
              roll_number: rollNumber.trim(),
              semester: semester.trim() || null,
              section: section.trim() || null,
              accessibility: {
                ...DEFAULT_ACCESSIBILITY,
                blindness_type: blindnessType,
                contrast_theme: contrastTheme,
                voice_assistant_enabled: voiceAssistantEnabled,
                typing_char_echo: typingCharEcho,
              },
            }),
      })

      navigate('/login', {
        replace: true,
        state: { message: 'Account created successfully. Please sign in.' },
      })
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Unable to complete registration. Please try again.',
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-2xl px-6 py-12">
      <div className="rounded-md border border-slate-200 bg-white p-8">
        <h1 className="text-2xl font-bold text-slate-900">Create an Examora account</h1>
        <p className="mt-2 text-sm text-slate-700">
          Faculty and students can register below. Visually impaired students do
          not need to self-register—faculty can also create accounts for them
          from the Faculty Dashboard.
        </p>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900"
          >
            <strong className="font-semibold">Registration error:</strong>{' '}
            {error}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} noValidate className="mt-6 space-y-6">
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium text-slate-900">
              Account type
            </legend>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="flex cursor-pointer items-center gap-3 rounded border border-slate-300 px-4 py-3 text-sm font-medium text-slate-900">
                <input
                  type="radio"
                  name="role"
                  value="faculty"
                  checked={role === 'faculty'}
                  onChange={() => setRole('faculty')}
                />
                Faculty account
              </label>
              <label className="flex cursor-pointer items-center gap-3 rounded border border-slate-300 px-4 py-3 text-sm font-medium text-slate-900">
                <input
                  type="radio"
                  name="role"
                  value="student"
                  checked={role === 'student'}
                  onChange={() => setRole('student')}
                />
                Student account
              </label>
            </div>
          </fieldset>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label htmlFor="reg-name" className="block text-sm font-medium text-slate-900">
                Full name <span className="text-slate-600">(required)</span>
              </label>
              <input
                id="reg-name"
                type="text"
                autoComplete="name"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                aria-invalid={Boolean(fieldErrors.fullName)}
                aria-describedby={fieldErrors.fullName ? 'reg-name-error' : undefined}
                className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
              />
              {fieldErrors.fullName && (
                <p id="reg-name-error" className="mt-1 text-sm text-amber-800">
                  {fieldErrors.fullName}
                </p>
              )}
            </div>

            <div>
              <label htmlFor="reg-email" className="block text-sm font-medium text-slate-900">
                Email address <span className="text-slate-600">(required)</span>
              </label>
              <input
                id="reg-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                aria-invalid={Boolean(fieldErrors.email)}
                aria-describedby={fieldErrors.email ? 'reg-email-error' : undefined}
                className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
              />
              {fieldErrors.email && (
                <p id="reg-email-error" className="mt-1 text-sm text-amber-800">
                  {fieldErrors.email}
                </p>
              )}
            </div>

            <div>
              <label htmlFor="reg-phone" className="block text-sm font-medium text-slate-900">
                Phone <span className="text-slate-600">(optional)</span>
              </label>
              <input
                id="reg-phone"
                type="tel"
                autoComplete="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
              />
            </div>

            <div>
              <label htmlFor="reg-password" className="block text-sm font-medium text-slate-900">
                Password <span className="text-slate-600">(required)</span>
              </label>
              <input
                id="reg-password"
                type="password"
                autoComplete="new-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                aria-invalid={Boolean(fieldErrors.password)}
                aria-describedby={fieldErrors.password ? 'reg-password-error' : 'reg-password-hint'}
                className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
              />
              <p id="reg-password-hint" className="mt-1 text-xs text-slate-600">
                Minimum 8 characters, including at least one letter and one number.
              </p>
              {fieldErrors.password && (
                <p id="reg-password-error" className="mt-1 text-sm text-amber-800">
                  {fieldErrors.password}
                </p>
              )}
            </div>

            <div>
              <label htmlFor="reg-confirm" className="block text-sm font-medium text-slate-900">
                Confirm password <span className="text-slate-600">(required)</span>
              </label>
              <input
                id="reg-confirm"
                type="password"
                autoComplete="new-password"
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                aria-invalid={Boolean(fieldErrors.confirmPassword)}
                aria-describedby={fieldErrors.confirmPassword ? 'reg-confirm-error' : undefined}
                className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
              />
              {fieldErrors.confirmPassword && (
                <p id="reg-confirm-error" className="mt-1 text-sm text-amber-800">
                  {fieldErrors.confirmPassword}
                </p>
              )}
            </div>
          </div>

          {role === 'faculty' ? (
            <fieldset className="space-y-4 border-t border-slate-200 pt-5">
              <legend className="text-base font-semibold text-slate-900">
                Faculty details
              </legend>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="fac-emp-id" className="block text-sm font-medium text-slate-900">
                    Employee ID
                  </label>
                  <input
                    id="fac-emp-id"
                    type="text"
                    value={employeeId}
                    onChange={(e) => setEmployeeId(e.target.value)}
                    className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
                  />
                </div>
                <div>
                  <label htmlFor="fac-dept" className="block text-sm font-medium text-slate-900">
                    Department
                  </label>
                  <input
                    id="fac-dept"
                    type="text"
                    value={department}
                    onChange={(e) => setDepartment(e.target.value)}
                    className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
                  />
                </div>
                <div>
                  <label htmlFor="fac-desig" className="block text-sm font-medium text-slate-900">
                    Designation
                  </label>
                  <input
                    id="fac-desig"
                    type="text"
                    value={designation}
                    onChange={(e) => setDesignation(e.target.value)}
                    className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
                  />
                </div>
                <div>
                  <label htmlFor="fac-inst" className="block text-sm font-medium text-slate-900">
                    Institution
                  </label>
                  <input
                    id="fac-inst"
                    type="text"
                    value={institution}
                    onChange={(e) => setInstitution(e.target.value)}
                    className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label htmlFor="fac-bio" className="block text-sm font-medium text-slate-900">
                    Faculty notes / bio
                  </label>
                  <textarea
                    id="fac-bio"
                    rows={3}
                    value={bio}
                    onChange={(e) => setBio(e.target.value)}
                    className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
                  />
                </div>
              </div>
            </fieldset>
          ) : (
            <fieldset className="space-y-4 border-t border-slate-200 pt-5">
              <legend className="text-base font-semibold text-slate-900">
                Student &amp; accessibility details
              </legend>
              <div className="grid gap-4 sm:grid-cols-3">
                <div>
                  <label htmlFor="stu-roll" className="block text-sm font-medium text-slate-900">
                    Roll number <span className="text-slate-600">(required)</span>
                  </label>
                  <input
                    id="stu-roll"
                    type="text"
                    required
                    value={rollNumber}
                    onChange={(e) => setRollNumber(e.target.value)}
                    aria-invalid={Boolean(fieldErrors.rollNumber)}
                    aria-describedby={fieldErrors.rollNumber ? 'stu-roll-error' : undefined}
                    className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
                  />
                  {fieldErrors.rollNumber && (
                    <p id="stu-roll-error" className="mt-1 text-sm text-amber-800">
                      {fieldErrors.rollNumber}
                    </p>
                  )}
                </div>
                <div>
                  <label htmlFor="stu-sem" className="block text-sm font-medium text-slate-900">
                    Semester
                  </label>
                  <input
                    id="stu-sem"
                    type="text"
                    value={semester}
                    onChange={(e) => setSemester(e.target.value)}
                    className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
                  />
                </div>
                <div>
                  <label htmlFor="stu-sec" className="block text-sm font-medium text-slate-900">
                    Section
                  </label>
                  <input
                    id="stu-sec"
                    type="text"
                    value={section}
                    onChange={(e) => setSection(e.target.value)}
                    className="mt-1.5 block w-full rounded border border-slate-300 px-3 py-2 text-slate-900"
                  />
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="stu-blindness" className="block text-sm font-medium text-slate-900">
                    Visual impairment / blindness type
                  </label>
                  <select
                    id="stu-blindness"
                    value={blindnessType}
                    onChange={(e) => setBlindnessType(e.target.value as BlindnessType)}
                    className="mt-1.5 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-slate-900"
                  >
                    {BLINDNESS_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="stu-contrast" className="block text-sm font-medium text-slate-900">
                    Preferred contrast theme
                  </label>
                  <select
                    id="stu-contrast"
                    value={contrastTheme}
                    onChange={(e) => setContrastTheme(e.target.value as ContrastTheme)}
                    className="mt-1.5 block w-full rounded border border-slate-300 bg-white px-3 py-2 text-slate-900"
                  >
                    {CONTRAST_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="space-y-2">
                <label className="flex items-center gap-3 text-sm text-slate-900">
                  <input
                    type="checkbox"
                    checked={voiceAssistantEnabled}
                    onChange={(e) => setVoiceAssistantEnabled(e.target.checked)}
                  />
                  Enable full voice assistant (reader mode)
                </label>
                <label className="flex items-center gap-3 text-sm text-slate-900">
                  <input
                    type="checkbox"
                    checked={typingCharEcho}
                    onChange={(e) => setTypingCharEcho(e.target.checked)}
                  />
                  Speak each typed character aloud while answering
                </label>
              </div>
            </fieldset>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? 'Creating account…' : `Create ${role} account`}
          </button>
        </form>

        <p className="mt-6 text-sm text-slate-700">
          Already have an account?{' '}
          <Link
            to="/login"
            className="font-medium text-blue-800 underline underline-offset-2 hover:text-blue-950"
          >
            Sign in
          </Link>
        </p>
      </div>
    </div>
  )
}
