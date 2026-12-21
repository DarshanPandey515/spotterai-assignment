import { lazy, Suspense } from 'react'
import { useCallback, useRef, useState } from 'react'
import { ForecastPanel } from '../features/forecast/ForecastPanel'
import type { MapHandle } from '../map/RouteMap'
import { emptyPoints } from '../map/sources'
import { RouteList } from '../features/routes/RouteList'
import { Checkpoints } from '../features/routes/CheckpointDetails'
import { ConnectionStatus } from '../components/ConnectionStatus'
import { useConnection } from '../features/connection/useConnection'
import { TripForm } from '../features/trip/TripForm'
import { useTrip } from '../features/trip/useTrip'

const RouteMap = lazy(() => import('../map/RouteMap'))
const noRoutes: import('../api/types').Route[] = []

export default function App() {
  const map = useRef<MapHandle | null>(null)
  const latestFrame = useRef(emptyPoints)
  const attachMap = useCallback((handle: MapHandle | null) => {
    map.current = handle
    handle?.setFrame(latestFrame.current)
  }, [])
  const setFrame = useCallback<MapHandle['setFrame']>((frame) => {
    latestFrame.current = frame
    map.current?.setFrame(frame)
  }, [])
  const connection = useConnection()
  const trip = useTrip()
  const [selection, setSelection] = useState<{
    generation: number
    routeId: number
  } | null>(null)
  const [checkpoint, setCheckpoint] = useState<{
    generation: number
    routeId: number
    index: number
  } | null>(null)
  const assessment = trip.assessment
  const selectedId =
    selection?.generation === assessment?.generation
      ? (selection?.routeId ?? null)
      : (assessment?.result.recommended_route_id ??
        assessment?.result.routes[0]?.id ??
        null)
  const selectedRoute = assessment?.result.routes.find(
    (route) => route.id === selectedId,
  )
  const selectedCheckpoint =
    checkpoint?.generation === assessment?.generation &&
    checkpoint?.routeId === selectedId
      ? (checkpoint?.index ?? null)
      : null
  const selectRoute = (id: number) => {
    if (assessment)
      setSelection({ generation: assessment.generation, routeId: id })
    setCheckpoint(null)
  }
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
          {assessment && (
            <RouteList
              result={assessment.result}
              selectedId={selectedId}
              onSelect={selectRoute}
              previous={trip.pending || Boolean(trip.error)}
            />
          )}
        </aside>
        <section
          aria-label="Trip results"
          className="space-y-4 p-4 sm:p-6 lg:sticky lg:top-0 lg:self-start"
        >
          <Suspense
            fallback={
              <div
                role="status"
                className="h-[440px] rounded-xl border border-ink/10 bg-ink/5 p-6 text-sm"
              >
                Loading map…
              </div>
            }
          >
            <RouteMap
              ref={attachMap}
              routes={assessment?.result.routes ?? noRoutes}
              generation={assessment?.generation ?? 0}
              selectedId={selectedId}
              onSelect={selectRoute}
              onCheckpoint={(routeId, index) => {
                if (assessment) {
                  setSelection({ generation: assessment.generation, routeId })
                  setCheckpoint({
                    generation: assessment.generation,
                    routeId,
                    index,
                  })
                }
              }}
            />
          </Suspense>
          {(trip.pending || trip.error) && assessment && (
            <p className="text-xs font-medium">
              Map and forecast show the previous assessment.
            </p>
          )}
          <ForecastPanel
            route={selectedRoute}
            generation={assessment?.generation ?? 0}
            load={assessment?.input.load_lb ?? 0}
            capabilities={connection.capabilities}
            onFrame={setFrame}
          />
          {selectedRoute ? (
            <Checkpoints
              route={selectedRoute}
              selected={selectedCheckpoint}
              onSelect={(index) =>
                setCheckpoint({
                  generation: assessment!.generation,
                  routeId: selectedRoute.id,
                  index,
                })
              }
            />
          ) : (
            <p className="text-sm text-ink/55">
              Enter a trip to compare routes.
            </p>
          )}
        </section>
      </main>
    </div>
  )
}
