import { API_CONFIG, buildApiUrl } from './config'

export type ApiErrorCode = 'config' | 'timeout' | 'network' | 'http' | 'parse'

export class ApiError extends Error {
  readonly code: ApiErrorCode
  readonly status?: number
  readonly details?: unknown

  constructor(
    message: string,
    code: ApiErrorCode,
    options?: { status?: number; details?: unknown; cause?: unknown },
  ) {
    super(message, options?.cause !== undefined ? { cause: options.cause } : undefined)
    this.name = 'ApiError'
    this.code = code
    this.status = options?.status
    this.details = options?.details
  }
}

export interface RequestOptions extends Omit<RequestInit, 'body' | 'method'> {
  body?: unknown
  timeoutMs?: number
}

function extractErrorMessage(payload: unknown, fallback: string): string {
  if (payload && typeof payload === 'object' && 'detail' in payload) {
    const detail = (payload as { detail: unknown }).detail
    if (typeof detail === 'string' && detail.trim()) {
      return detail
    }
    if (
      detail &&
      typeof detail === 'object' &&
      'message' in detail &&
      typeof (detail as { message: unknown }).message === 'string'
    ) {
      return (detail as { message: string }).message
    }
  }
  return fallback
}

async function parseResponseBody(response: Response): Promise<unknown> {
  if (response.status === 204) {
    return undefined
  }
  const contentType = response.headers.get('content-type') ?? ''
  if (contentType.includes('application/json')) {
    return response.json()
  }
  const text = await response.text()
  return text || undefined
}

export async function apiRequest<T>(
  path: string,
  method: string,
  options: RequestOptions = {},
): Promise<T> {
  const { body, timeoutMs = API_CONFIG.timeoutMs, signal, headers, ...rest } = options

  let url: string
  try {
    url = buildApiUrl(path)
  } catch (error) {
    throw new ApiError(
      error instanceof Error ? error.message : 'API base URL is not configured.',
      'config',
      { cause: error },
    )
  }

  const controller = new AbortController()
  let timedOut = false
  const timeoutId = globalThis.setTimeout(() => {
    timedOut = true
    controller.abort()
  }, timeoutMs)

  const handleExternalAbort = () => controller.abort(signal?.reason)
  if (signal) {
    if (signal.aborted) {
      globalThis.clearTimeout(timeoutId)
      controller.abort(signal.reason)
    } else {
      signal.addEventListener('abort', handleExternalAbort, { once: true })
    }
  }

  const requestHeaders = new Headers(headers)
  if (!requestHeaders.has('Accept')) {
    requestHeaders.set('Accept', 'application/json')
  }

  let serializedBody: BodyInit | undefined
  if (body !== undefined) {
    if (body instanceof FormData || body instanceof Blob || typeof body === 'string') {
      serializedBody = body
    } else {
      if (!requestHeaders.has('Content-Type')) {
        requestHeaders.set('Content-Type', 'application/json')
      }
      serializedBody = JSON.stringify(body)
    }
  }

  try {
    const response = await fetch(url, {
      ...rest,
      method,
      headers: requestHeaders,
      body: serializedBody,
      signal: controller.signal,
    })

    let data: unknown
    try {
      data = await parseResponseBody(response)
    } catch (error) {
      throw new ApiError(
        'Received an unreadable response from the backend server.',
        'parse',
        { status: response.status, cause: error },
      )
    }

    if (!response.ok) {
      const message = extractErrorMessage(
        data,
        `Request failed with status ${response.status} ${response.statusText}`.trim(),
      )
      throw new ApiError(message, 'http', {
        status: response.status,
        details: data,
      })
    }

    return data as T
  } catch (error) {
    if (error instanceof ApiError) {
      throw error
    }
    if (timedOut) {
      throw new ApiError(
        'The request to the backend server timed out. Check that FastAPI is running.',
        'timeout',
        { cause: error },
      )
    }
    if (signal?.aborted) {
      throw error
    }
    throw new ApiError(
      'Unable to connect to the backend server. Check that FastAPI is running and CORS allows this origin.',
      'network',
      { cause: error },
    )
  } finally {
    globalThis.clearTimeout(timeoutId)
    if (signal) {
      signal.removeEventListener('abort', handleExternalAbort)
    }
  }
}

export const apiClient = {
  get: <T>(path: string, options?: Omit<RequestOptions, 'body'>) =>
    apiRequest<T>(path, 'GET', options),
  post: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'body'>) =>
    apiRequest<T>(path, 'POST', { ...options, body }),
  put: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'body'>) =>
    apiRequest<T>(path, 'PUT', { ...options, body }),
  patch: <T>(path: string, body?: unknown, options?: Omit<RequestOptions, 'body'>) =>
    apiRequest<T>(path, 'PATCH', { ...options, body }),
  delete: <T>(path: string, options?: Omit<RequestOptions, 'body'>) =>
    apiRequest<T>(path, 'DELETE', options),
}
