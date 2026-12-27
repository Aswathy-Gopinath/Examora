import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, getBackendHealth } from './api'
import type { HealthResponse } from './api'

type ConnectionState =
  | { status: 'loading' }
  | { status: 'connected'; data: HealthResponse }
  | { status: 'error'; message: string }

function App() {
  const [connection, setConnection] = useState<ConnectionState>({
    status: 'loading',
  })
  const activeControllerRef = useRef<AbortController | null>(null)

  const checkBackend = useCallback(async () => {
    activeControllerRef.current?.abort()
    const controller = new AbortController()
    activeControllerRef.current = controller

    setConnection({ status: 'loading' })

    try {
      const data = await getBackendHealth(controller.signal)
      if (!controller.signal.aborted) {
        setConnection({ status: 'connected', data })
      }
    } catch (error) {
      if (controller.signal.aborted) {
        return
      }
      const message =
        error instanceof ApiError
          ? error.message
          : 'An unexpected error occurred while checking the backend connection.'
      setConnection({ status: 'error', message })
    }
  }, [])

  useEffect(() => {
    void checkBackend()
    return () => {
      activeControllerRef.current?.abort()
    }
  }, [checkBackend])

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:rounded focus:bg-slate-900 focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-white"
      >
        Skip to main content
      </a>

      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-4xl px-6 py-5 flex items-center justify-between">
          <span className="text-xl font-bold tracking-tight text-slate-900">
            Examora
          </span>
          <span className="text-sm text-slate-600">
            Accessible Examination Platform
          </span>
        </div>
      </header>

      <main id="main-content" className="flex-1">
        <div className="mx-auto max-w-4xl px-6 py-16">
          <h1 className="text-4xl font-bold tracking-tight text-slate-900">
            Examora
          </h1>
          <p className="mt-4 max-w-2xl text-lg text-slate-700">
            An accessible, voice-assisted examination platform built to help
            blind, low-vision, and colorblind students take examinations
            independently, while giving faculty structured tools to author,
            audit, and evaluate question papers.
          </p>

          <section
            aria-labelledby="backend-status-heading"
            className="mt-10 rounded-md border border-slate-200 bg-white p-5"
          >
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2
                  id="backend-status-heading"
                  className="text-base font-semibold text-slate-900"
                >
                  Backend Connection Status
                </h2>
                <div role="status" aria-live="polite" className="mt-1 text-sm">
                  {connection.status === 'loading' && (
                    <p className="text-slate-700">
                      Checking connection to the backend API…
                    </p>
                  )}
                  {connection.status === 'connected' && (
                    <p className="text-slate-900">
                      <span
                        aria-hidden="true"
                        className="mr-2 inline-block font-bold text-blue-700"
                      >
                        ✓
                      </span>
                      <strong>Connected:</strong> {connection.data.service} (v
                      {connection.data.version}, {connection.data.environment},
                      status: {connection.data.status})
                    </p>
                  )}
                  {connection.status === 'error' && (
                    <p className="text-slate-900">
                      <span
                        aria-hidden="true"
                        className="mr-2 inline-block font-bold text-amber-700"
                      >
                        !
                      </span>
                      <strong>Disconnected:</strong> {connection.message}
                    </p>
                  )}
                </div>
              </div>

              <button
                type="button"
                onClick={() => void checkBackend()}
                disabled={connection.status === 'loading'}
                className="rounded border border-slate-300 bg-slate-50 px-4 py-2 text-sm font-medium text-slate-900 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {connection.status === 'loading' ? 'Checking…' : 'Retry'}
              </button>
            </div>
          </section>

          <section aria-labelledby="project-overview-heading" className="mt-12">
            <h2
              id="project-overview-heading"
              className="text-xl font-semibold text-slate-900"
            >
              Project Focus
            </h2>
            <ul className="mt-4 grid gap-4 sm:grid-cols-2">
              <li className="rounded-md border border-slate-200 bg-white p-5">
                <h3 className="font-semibold text-slate-900">
                  Inclusive Exam Experience
                </h3>
                <p className="mt-1 text-sm text-slate-700">
                  Voice-guided navigation, speech-to-text answering, typed
                  character echo, low-vision scaling, and colorblind-safe
                  presentation.
                </p>
              </li>
              <li className="rounded-md border border-slate-200 bg-white p-5">
                <h3 className="font-semibold text-slate-900">
                  Faculty Authoring &amp; Auditing
                </h3>
                <p className="mt-1 text-sm text-slate-700">
                  Manual and uploaded question papers, LaTeX math equations,
                  accessibility readiness checks, and exam-window simulation.
                </p>
              </li>
              <li className="rounded-md border border-slate-200 bg-white p-5">
                <h3 className="font-semibold text-slate-900">
                  Reliable Evaluation
                </h3>
                <p className="mt-1 text-sm text-slate-700">
                  Automatic MCQ grading with optional spoken review, and saved
                  descriptive answer sheets for faculty evaluation.
                </p>
              </li>
              <li className="rounded-md border border-slate-200 bg-white p-5">
                <h3 className="font-semibold text-slate-900">
                  Web &amp; Android Ready
                </h3>
                <p className="mt-1 text-sm text-slate-700">
                  Built on a single React and TypeScript codebase designed to
                  support web browsers and Android via Capacitor.
                </p>
              </li>
            </ul>
          </section>

          <p className="mt-10 text-sm text-slate-600">
            Status: Frontend and backend health-check integration active.
            Authentication and database integration will be added in upcoming
            phases.
          </p>
        </div>
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-4xl px-6 py-4 text-sm text-slate-600">
          Examora &mdash; Final-Year B.Tech Computer Science Major Project
        </div>
      </footer>
    </div>
  )
}

export default App
