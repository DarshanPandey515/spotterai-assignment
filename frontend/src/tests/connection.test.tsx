import { act, renderHook } from '@testing-library/react'
import { StrictMode } from 'react'
import { afterEach, expect, it, vi } from 'vitest'
import { warmup } from '../features/connection/warmup'
import { useConnection } from '../features/connection/useConnection'
import { request, ApiError } from '../api/client'

const ok = () => new Response(JSON.stringify({ status: 'ok' }))
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

it('warms once with no keep-alive', async () => {
  vi.useFakeTimers()
  const fetch = vi.fn().mockResolvedValue(ok())
  vi.stubGlobal('fetch', fetch)
  const update = vi.fn()
  await warmup(new AbortController().signal, update)
  await vi.advanceTimersByTimeAsync(60000)
  expect(fetch).toHaveBeenCalledTimes(1)
  expect(update.mock.calls.map(([status]) => status)).toEqual([
    'checking',
    'ready',
  ])
})

it('retries with backoff then enables submission after the deadline', async () => {
  vi.useFakeTimers()
  const fetch = vi.fn().mockRejectedValue(new TypeError('offline'))
  vi.stubGlobal('fetch', fetch)
  const update = vi.fn()
  const task = warmup(new AbortController().signal, update)
  await vi.advanceTimersByTimeAsync(30000)
  await task
  expect(update).toHaveBeenLastCalledWith('unavailable')
  expect(fetch.mock.calls.length).toBeLessThan(10)
  const count = fetch.mock.calls.length
  await vi.advanceTimersByTimeAsync(60000)
  expect(fetch).toHaveBeenCalledTimes(count)
})

it('makes only one active mount sequence in strict mode', async () => {
  vi.useFakeTimers()
  const fetch = vi.fn().mockImplementation(() => Promise.resolve(ok()))
  vi.stubGlobal('fetch', fetch)
  const { unmount } = renderHook(useConnection, { wrapper: StrictMode })
  await act(() => vi.advanceTimersByTimeAsync(10))
  expect(fetch.mock.calls.filter(([url]) => url === '/health/')).toHaveLength(1)
  unmount()
})

it('aborts a stalled client request after 35 seconds', async () => {
  vi.useFakeTimers()
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation(
      (_url, { signal }) =>
        new Promise((_resolve, reject) => {
          signal.addEventListener('abort', () =>
            reject(new DOMException('Aborted', 'AbortError')),
          )
        }),
    ),
  )
  const promise = request('/api/trips/', { body: {} }).catch(
    (error: unknown) => error,
  )
  await vi.advanceTimersByTimeAsync(35000)
  const error = await promise
  expect(error).toBeInstanceOf(ApiError)
  expect((error as ApiError).code).toBe('client_timeout')
})
