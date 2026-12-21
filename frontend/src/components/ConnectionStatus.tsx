import type { ConnectionStatus as Status } from '../features/connection/warmup'

const labels: Record<Status, string> = {
  checking: 'Checking connection…',
  waking: 'Waking the server…',
  ready: 'Server ready',
  unavailable: 'Server unavailable. Submit to try again.',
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
  return (
    <div className="text-xs text-ink/60">
      <p role="status" className="flex items-center gap-2">
        <span
          aria-hidden="true"
          className={`h-1.5 w-1.5 rounded-full ${status === 'ready' ? 'bg-ink' : 'bg-mute/40'}`}
        />
        {labels[status]}
      </p>
      {error && <p className="mt-2">{error}</p>}
      {(status === 'unavailable' || error) && (
        <button onClick={retry} className="mt-2 underline underline-offset-4">
          Retry connection
        </button>
      )}
    </div>
  )
}
