import { getHealth } from '../../api/endpoints'

export type ConnectionStatus = 'checking' | 'waking' | 'ready' | 'unavailable'

export async function warmup(
  signal: AbortSignal,
  update: (status: ConnectionStatus) => void,
) {
  const deadline = performance.now() + 30000
  let backoff = 1000
  const deadlineController = new AbortController()
  const timer = window.setTimeout(() => deadlineController.abort(), 30000)
  const combined = AbortSignal.any([signal, deadlineController.signal])
  update('checking')
  try {
    while (!combined.aborted) {
      try {
        const result = await getHealth(combined)
        if (combined.aborted) break
        if (result.status === 'ok') {
          update('ready')
          return
        }
      } catch {
        if (combined.aborted) break
      }
      update('waking')
      const remaining = deadline - performance.now()
      if (remaining <= 0) break
      await new Promise<void>((resolve) => {
        const finish = () => {
          window.clearTimeout(pause)
          combined.removeEventListener('abort', finish)
          resolve()
        }
        const pause = window.setTimeout(finish, Math.min(backoff, remaining))
        combined.addEventListener('abort', finish, { once: true })
      })
      backoff = Math.min(backoff * 2, 8000)
    }
    if (!signal.aborted) update('unavailable')
  } finally {
    window.clearTimeout(timer)
  }
}
