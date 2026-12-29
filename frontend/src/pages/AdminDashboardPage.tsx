import { useCallback, useEffect, useState } from 'react'
import { ApiError, fetchAdminUsers } from '../api'
import { useAuth } from '../providers/AuthProvider'
import type { AdminUserItem } from '../types/auth'

export function AdminDashboardPage() {
  const { session, userDetails } = useAuth()
  const [users, setUsers] = useState<AdminUserItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadUsers = useCallback(async () => {
    if (!session) return
    setLoading(true)
    setError(null)
    try {
      const data = await fetchAdminUsers(session.access_token)
      setUsers(data)
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : 'Unable to load users.',
      )
    } finally {
      setLoading(false)
    }
  }, [session])

  useEffect(() => {
    void loadUsers()
  }, [loadUsers])

  const counts = {
    total: users.length,
    faculty: users.filter((u) => u.role === 'faculty').length,
    student: users.filter((u) => u.role === 'student').length,
    admin: users.filter((u) => u.role === 'admin').length,
  }

  return (
    <div className="mx-auto max-w-5xl px-6 py-10 space-y-8">
      <div>
        <h1 className="text-3xl font-bold text-slate-900">Admin Dashboard</h1>
        <p className="mt-2 text-slate-700">
          Signed in as{' '}
          <strong className="font-semibold">
            {userDetails?.profile.full_name}
          </strong>
          . Role-verified directory of all Examora accounts.
        </p>
      </div>

      <dl className="grid gap-4 sm:grid-cols-4">
        {[
          { label: 'Total accounts', value: counts.total },
          { label: 'Faculty', value: counts.faculty },
          { label: 'Students', value: counts.student },
          { label: 'Admins', value: counts.admin },
        ].map((item) => (
          <div
            key={item.label}
            className="rounded-md border border-slate-200 bg-white p-5"
          >
            <dt className="text-sm text-slate-600">{item.label}</dt>
            <dd className="mt-1 text-2xl font-bold text-slate-900">
              {item.value}
            </dd>
          </div>
        ))}
      </dl>

      <section
        aria-labelledby="admin-users-heading"
        className="rounded-md border border-slate-200 bg-white p-6"
      >
        <div className="flex items-center justify-between gap-4">
          <h2 id="admin-users-heading" className="text-lg font-semibold text-slate-900">
            User Directory
          </h2>
          <button
            type="button"
            onClick={() => void loadUsers()}
            disabled={loading}
            className="rounded border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm font-medium text-slate-900 hover:bg-slate-100 disabled:opacity-60"
          >
            Refresh
          </button>
        </div>

        {error && (
          <div
            role="alert"
            className="mt-4 rounded border border-amber-400 bg-amber-50 px-4 py-3 text-sm text-slate-900"
          >
            {error}
          </div>
        )}

        {loading ? (
          <p className="mt-4 text-sm text-slate-700">Loading users…</p>
        ) : (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-slate-700">
                  <th className="py-2 pr-4 font-semibold">Name</th>
                  <th className="py-2 pr-4 font-semibold">Email</th>
                  <th className="py-2 pr-4 font-semibold">Role</th>
                  <th className="py-2 font-semibold">Status</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id} className="border-b border-slate-100">
                    <td className="py-2.5 pr-4 font-medium text-slate-900">
                      {u.full_name}
                    </td>
                    <td className="py-2.5 pr-4 text-slate-700">{u.email}</td>
                    <td className="py-2.5 pr-4 text-slate-900">{u.role}</td>
                    <td className="py-2.5 text-slate-700">
                      {u.is_active ? 'Active' : 'Inactive'}
                      {u.must_change_password ? ' · Password change required' : ''}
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
