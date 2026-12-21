import type { ErrorBody } from './types'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly fields: ErrorBody['fields']

  constructor(status: number, error: ErrorBody) {
    super(error.message)
    this.name = 'ApiError'
    this.status = status
    this.code = error.code
    this.fields = error.fields
  }
}

export function backendUrl(path: string) {
  return `${(import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')}${path}`
}

export async function request<T>(
  path: string,
  options: {
    signal?: AbortSignal
    body?: unknown
    timeout?: number
  } = {},
): Promise<T> {
  const controller = new AbortController()
  const timer = window.setTimeout(
    () => controller.abort(),
    options.timeout ?? 35000,
  )
  const signal = options.signal
    ? AbortSignal.any([options.signal, controller.signal])
    : controller.signal
  try {
    const response = await fetch(backendUrl(path), {
      signal,
      method: options.body === undefined ? 'GET' : 'POST',
      headers:
        options.body === undefined
          ? undefined
          : { 'Content-Type': 'application/json' },
      body:
        options.body === undefined ? undefined : JSON.stringify(options.body),
    })
    let data: unknown
    try {
      data = await response.json()
    } catch {
      throw new ApiError(response.status, {
        code: 'invalid_response',
        message: 'The server returned an unreadable response.',
        fields: {},
      })
    }
    if (!response.ok) {
      const envelope = data as { error?: ErrorBody }
      throw new ApiError(
        response.status,
        envelope.error ?? {
          code: 'request_failed',
          message: 'The request could not be completed.',
          fields: {},
        },
      )
    }
    return data as T
  } catch (error) {
    if (options.signal?.aborted) throw error
    if (controller.signal.aborted) {
      throw new ApiError(504, {
        code: 'client_timeout',
        message: 'The request timed out. Try again.',
        fields: {},
      })
    }
    if (error instanceof ApiError) throw error
    throw new ApiError(0, {
      code: 'network_error',
      message: 'Cannot reach the server. Check your connection and retry.',
      fields: {},
    })
  } finally {
    window.clearTimeout(timer)
  }
}
