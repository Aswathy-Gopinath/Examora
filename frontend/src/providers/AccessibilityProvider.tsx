import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { useAuth } from './AuthProvider'
import { DEFAULT_ACCESSIBILITY } from '../types/auth'
import type { AccessibilityPreferencesInput } from '../types/auth'

interface AccessibilityContextValue {
  preferences: AccessibilityPreferencesInput
  setPreviewPreferences: (prefs: AccessibilityPreferencesInput | null) => void
}

const AccessibilityContext = createContext<AccessibilityContextValue | null>(null)

function applyPreferencesToDocument(prefs: AccessibilityPreferencesInput) {
  const root = document.documentElement
  root.setAttribute('data-contrast-theme', prefs.contrast_theme)
  root.setAttribute('data-dyslexia-font', prefs.dyslexia_friendly_font ? 'true' : 'false')
  root.style.setProperty('--examora-font-scale', String(prefs.font_scale))
  root.style.setProperty('--examora-line-height', String(prefs.line_height))
  root.style.setProperty('--examora-letter-spacing', `${prefs.letter_spacing}em`)
}

export function AccessibilityProvider({ children }: { children: ReactNode }) {
  const { userDetails } = useAuth()
  const [preview, setPreview] = useState<AccessibilityPreferencesInput | null>(null)

  const activePreferences = useMemo<AccessibilityPreferencesInput>(() => {
    if (preview) return preview
    if (userDetails?.profile.role === 'student' && userDetails.accessibility_profile) {
      return {
        ...DEFAULT_ACCESSIBILITY,
        ...userDetails.accessibility_profile,
      }
    }
    return DEFAULT_ACCESSIBILITY
  }, [preview, userDetails])

  useEffect(() => {
    applyPreferencesToDocument(activePreferences)
  }, [activePreferences])

  // Clear preview if user logs out.
  useEffect(() => {
    if (!userDetails) {
      setPreview(null)
    }
  }, [userDetails])

  const value = useMemo<AccessibilityContextValue>(
    () => ({
      preferences: activePreferences,
      setPreviewPreferences: setPreview,
    }),
    [activePreferences],
  )

  return (
    <AccessibilityContext.Provider value={value}>
      {children}
    </AccessibilityContext.Provider>
  )
}

export function useAccessibility(): AccessibilityContextValue {
  const ctx = useContext(AccessibilityContext)
  if (!ctx) {
    throw new Error('useAccessibility must be used inside an AccessibilityProvider.')
  }
  return ctx
}
