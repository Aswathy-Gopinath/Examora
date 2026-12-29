import { createClient } from '@supabase/supabase-js'
import type { SupabaseClient } from '@supabase/supabase-js'

const rawSupabaseUrl = import.meta.env.VITE_SUPABASE_URL?.trim() ?? ''
const rawPublishableKey =
  import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY?.trim() ?? ''

const normalizedSupabaseUrl = rawSupabaseUrl.replace(/\/+$/, '')

export const SUPABASE_CONFIG = {
  url: normalizedSupabaseUrl,
  publishableKey: rawPublishableKey,
} as const

export const isSupabaseConfigured: boolean = Boolean(
  SUPABASE_CONFIG.url && SUPABASE_CONFIG.publishableKey,
)

let supabaseInstance: SupabaseClient | null = null

export function getSupabaseClient(): SupabaseClient {
  if (!isSupabaseConfigured) {
    throw new Error(
      'Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY in frontend/.env.',
    )
  }

  if (SUPABASE_CONFIG.url.includes('/rest/v1')) {
    throw new Error(
      'VITE_SUPABASE_URL should be the project base URL (https://<project-ref>.supabase.co) without /rest/v1/.',
    )
  }

  if (!supabaseInstance) {
    supabaseInstance = createClient(
      SUPABASE_CONFIG.url,
      SUPABASE_CONFIG.publishableKey,
      {
        auth: {
          persistSession: true,
          autoRefreshToken: true,
          detectSessionInUrl: true,
        },
      },
    )
  }

  return supabaseInstance
}

export const supabase: SupabaseClient | null =
  isSupabaseConfigured && !SUPABASE_CONFIG.url.includes('/rest/v1')
    ? getSupabaseClient()
    : null
