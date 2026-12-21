import { ConnectionStatus } from '../components/ConnectionStatus'
import { useConnection } from '../features/connection/useConnection'
import { TripForm } from '../features/trip/TripForm'
import { useTrip } from '../features/trip/useTrip'

export default function App() {
  const connection = useConnection()
  const trip = useTrip()
  const blocked =
    connection.status === 'checking' || connection.status === 'waking'
  return (
    <div className="min-h-screen">
      <header className="flex items-center justify-between border-b border-ink/10 px-6 py-5">
        <h1 className="text-xl font-semibold tracking-tight">
          SpotterAI<span className="ml-2 text-ink/40">/</span>
        </h1>
        <span className="text-xs text-ink/50">Weather-aware routing</span>
      </header>
      <main className="grid lg:grid-cols-[352px_minmax(0,1fr)]">
        <aside className="space-y-6 border-b border-ink/10 p-6 lg:border-r lg:border-b-0">
          <div>
            <h2 className="mb-2 text-lg font-medium tracking-tight">
              Plan a trip
            </h2>
            <ConnectionStatus
              status={connection.status}
              error={connection.capabilityError}
              retry={connection.retry}
            />
          </div>
          <TripForm
            capabilities={connection.capabilities}
            blocked={blocked}
            pending={trip.pending}
            error={trip.error}
            onSubmit={(input) => {
              void trip.submit(input)
            }}
          />
          {trip.pending && (
            <p role="status" className="text-xs text-ink/60">
              {trip.slow
                ? 'Taking longer than usual. You can keep this page open.'
                : 'Comparing routes and checkpoint weather…'}
            </p>
          )}
          {trip.error && (
            <div
              role="alert"
              className="rounded-lg border border-ink/20 p-3 text-sm"
            >
              <p>{trip.error.message}</p>
              <p className="mt-1 text-xs text-ink/60">
                Review the inputs and compare again.
              </p>
            </div>
          )}
        </aside>
        <section aria-label="Trip results" className="p-8">
          <p className="text-sm text-ink/55">Enter a trip to compare routes.</p>
        </section>
      </main>
    </div>
  )
}
