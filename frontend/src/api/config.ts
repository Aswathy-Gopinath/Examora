const rawBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim() ?? ''

export const API_CONFIG = {
  baseUrl: rawBaseUrl.replace(/\/+$/, ''),
  v1Prefix: '/api/v1',
  timeoutMs: 8000,
} as const

export function getApiBaseUrl(): string {
  if (!API_CONFIG.baseUrl) {
    throw new Error(
      'Missing VITE_API_BASE_URL environment variable. Configure it in frontend/.env before making API requests.',
    )
  }
  return API_CONFIG.baseUrl
}

export function buildApiUrl(path: string): string {
  const baseUrl = getApiBaseUrl()
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  return `${baseUrl}${normalizedPath}`
}
