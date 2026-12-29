import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react'
import type { ReactNode } from 'react'
import type { Session } from '@supabase/supabase-js'
import { ApiError, fetchCurrentUser } from '../api'
import { getSupabaseClient, isSupabaseConfigured } from '../lib/supabase'
import type { CurrentUserResponse, UserRole } from '../types/auth'

interface AuthContextValue {
  session: Session | null
  userDetails: CurrentUserResponse | null
  loading: boolean
  authError: string | null
  signIn: (email: string, password: string) => Promise<CurrentUserResponse>
  signOut: () => Promise<void>
  refreshProfile: () => Promise<CurrentUserResponse | null>
  clearError: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function getDashboardPathForRole(role: UserRole): string {
  switch (role) {
    case 'faculty':
      return '/faculty'
    case 'student':
      return '/student'
    case 'admin':
      return '/admin'
  }
}

function mapSupabaseAuthError(message: string): string {
  const lower = message.toLowerCase()
  if (lower.includes('invalid login credentials')) {
    return 'Incorrect email or password. Please try again.'
  }
  if (lower.includes('email not confirmed')) {
    return 'Your email address has not been confirmed yet. Check your inbox or contact your faculty.'
  }
  if (lower.includes('too many requests')) {
    return 'Too many login attempts. Please wait a moment and try again.'
  }
  return message
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null)
  const [userDetails, setUserDetails] = useState<CurrentUserResponse | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [authError, setAuthError] = useState<string | null>(null)
  const loadControllerRef = useRef<AbortController | null>(null)

  const loadBackendProfile = useCallback(
    async (activeSession: Session): Promise<CurrentUserResponse> => {
      loadControllerRef.current?.abort()
      const controller = new AbortController()
      loadControllerRef.current = controller

      const details = await fetchCurrentUser(
        activeSession.access_token,
        controller.signal,
      )
      setUserDetails(details)
      setAuthError(null)
      return details
    },
    [],
  )

  useEffect(() => {
    if (!isSupabaseConfigured) {
      setAuthError(
        'Supabase is not configured. Check VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY in frontend/.env.',
      )
      setLoading(false)
      return
    }

    const client = getSupabaseClient()
    let mounted = true

    const init = async () => {
      try {
        const { data, error } = await client.auth.getSession()
        if (!mounted) return
        if (error) {
          setAuthError(mapSupabaseAuthError(error.message))
          setSession(null)
          setUserDetails(null)
          return
        }

        const existingSession = data.session
        setSession(existingSession)
        if (existingSession) {
          try {
            await loadBackendProfile(existingSession)
          } catch (err) {
            if (!mounted) return
            if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
              await client.auth.signOut()
              setSession(null)
              setUserDetails(null)
              setAuthError(err.message)
            } else if (!(err instanceof DOMException && err.name === 'AbortError')) {
              setAuthError(
                err instanceof Error
                  ? err.message
                  : 'Unable to load your account profile from the backend.',
              )
            }
          }
        }
      } finally {
        if (mounted) {
          setLoading(false)
        }
      }
    }

    void init()

    const { data: listener } = client.auth.onAuthStateChange(
      (event, nextSession) => {
        if (!mounted) return
        setSession(nextSession)

        if (event === 'SIGNED_OUT' || !nextSession) {
          setUserDetails(null)
          return
        }

        if (event === 'TOKEN_REFRESHED' || event === 'SIGNED_IN') {
          void loadBackendProfile(nextSession).catch((err) => {
            if (!mounted) return
            if (err instanceof DOMException && err.name === 'AbortError') return
            setAuthError(
              err instanceof Error
                ? err.message
                : 'Unable to verify your session with the backend.',
            )
          })
        }
      },
    )

    return () => {
      mounted = false
      loadControllerRef.current?.abort()
      listener.subscription.unsubscribe()
    }
  }, [loadBackendProfile])

  const signIn = useCallback(
    async (email: string, password: string): Promise<CurrentUserResponse> => {
      setAuthError(null)
      const client = getSupabaseClient()
      const { data, error } = await client.auth.signInWithPassword({
        email: email.trim().toLowerCase(),
        password,
      })

      if (error || !data.session) {
        const message = mapSupabaseAuthError(
          error?.message ?? 'Unable to sign in. Please try again.',
        )
        setAuthError(message)
        throw new Error(message)
      }

      setSession(data.session)
      try {
        return await loadBackendProfile(data.session)
      } catch (err) {
        await client.auth.signOut()
        setSession(null)
        setUserDetails(null)
        const message =
          err instanceof Error
            ? err.message
            : 'Signed in, but failed to verify your Examora profile.'
        setAuthError(message)
        throw new Error(message)
      }
    },
    [loadBackendProfile],
  )

  const signOut = useCallback(async () => {
    setAuthError(null)
    if (isSupabaseConfigured) {
      await getSupabaseClient().auth.signOut()
    }
    setSession(null)
    setUserDetails(null)
  }, [])

  const refreshProfile = useCallback(async () => {
    if (!session) return null
    return loadBackendProfile(session)
  }, [loadBackendProfile, session])

  const clearError = useCallback(() => setAuthError(null), [])

  const value = useMemo<AuthContextValue>(
    () => ({
      session,
      userDetails,
      loading,
      authError,
      signIn,
      signOut,
      refreshProfile,
      clearError,
    }),
    [session, userDetails, loading, authError, signIn, signOut, refreshProfile, clearError],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside an AuthProvider.')
  }
  return ctx
}
