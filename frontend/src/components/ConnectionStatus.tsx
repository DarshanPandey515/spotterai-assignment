import type { ConnectionStatus as Status } from '../features/connection/warmup'
import { SquareLoad } from './oxyn/square-load'

const labels: Record<Status, { title: string; detail: string }> = {
  checking: {
    title: 'Connecting',
    detail: 'Checking the server connection.',
  },
  waking: {
    title: 'Starting services',
    detail: 'Waiting for the server to respond.',
  },
  ready: { title: 'Connected', detail: 'Ready to compare your trip.' },
  unavailable: {
    title: 'Connection unavailable',
    detail: 'You can still submit to try again.',
  },
}

export function ConnectionStatus({
  status,
  error,
  retry,
}: {
  status: Status
  error: string
  retry: () => void
}) {
  const loading = status === 'checking' || status === 'waking'
  const retryable = status === 'unavailable' || Boolean(error)

  return (
    <div className="rounded-xl border border-ink/10 bg-ink/[0.025] px-3 py-3">
      <div className="flex items-center gap-3">
        <div
          aria-hidden="true"
          className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-ink/10 bg-paper"
        >
          {loading ? (
            <SquareLoad
              size={26}
              density={5}
              dotSize={2}
              color="#0a0a0a"
              label="Connecting"
            />
          ) : (
            <svg
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="size-4"
            >
              <path
                d={
                  status === 'ready' ? 'm5 12 4 4L19 6' : 'm6 6 12 12M6 18 18 6'
                }
              />
            </svg>
          )}
        </div>
        <div role="status" className="min-w-0 flex-1">
          <p className="text-xs font-medium">{labels[status].title}</p>
          <p className="mt-0.5 text-[11px] leading-relaxed text-ink/55">
            {labels[status].detail}
          </p>
        </div>
        {retryable && (
          <button
            onClick={retry}
            className="shrink-0 rounded-md border border-ink/15 bg-paper px-2 py-1.5 text-xs hover:border-ink/40"
          >
            Retry
          </button>
        )}
      </div>
      {error && (
        <p className="mt-2 border-t border-ink/10 pt-2 text-xs leading-relaxed text-ink/60">
          {error}
        </p>
      )}
    </div>
  )
}
