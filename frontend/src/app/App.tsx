import { lazy, Suspense } from 'react'
import { useCallback, useRef, useState } from 'react'
import { ForecastPanel } from '../features/forecast/ForecastPanel'
import type { MapHandle } from '../map/RouteMap'
import { emptyPoints } from '../map/sources'
import { duration, number } from '../lib/formatting'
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
    <main className="min-h-screen bg-paper lg:grid lg:h-dvh lg:grid-cols-[320px_minmax(0,1fr)] lg:overflow-hidden">
      <aside className="space-y-5 border-b border-ink/10 p-5 lg:overflow-y-auto lg:border-r lg:border-b-0">
        <div className="space-y-4">
          <h1 className="text-xl font-medium tracking-tight">Plan a trip</h1>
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
          resultGeneration={assessment?.generation}
          onSubmit={(input) => {
            void trip.submit(input)
          }}
        />
        {trip.pending && (
          <p role="status" className="text-xs leading-relaxed text-ink/60">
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
        className="flex min-h-0 flex-col gap-3 p-3 sm:p-4 lg:h-dvh lg:overflow-y-auto"
      >
        <div className="flex min-h-[520px] flex-1 flex-col overflow-hidden rounded-xl border border-ink/15 bg-paper">
          <div className="flex min-h-14 shrink-0 flex-wrap items-center justify-between gap-2 border-b border-ink/10 px-4 py-3">
            <div className="flex items-center gap-2.5">
              <span
                aria-hidden="true"
                className="flex size-6 items-center justify-center rounded-md border border-ink/15 text-xs tabular-nums"
              >
                {selectedId ?? '·'}
              </span>
              <h2 className="text-sm font-medium">
                {selectedRoute ? `Route ${selectedRoute.id}` : 'Route overview'}
              </h2>
              {selectedRoute?.is_recommended && (
                <span className="rounded-full bg-ink/5 px-2 py-1 text-[10px] text-ink/65">
                  Recommended
                </span>
              )}
            </div>
            <p className="text-xs tabular-nums text-ink/55">
              {selectedRoute
                ? `${duration(selectedRoute.duration_hours)} · ${number(selectedRoute.distance_miles)} mi`
                : 'Your routes will appear here'}
            </p>
          </div>
          <Suspense
            fallback={
              <div
                role="status"
                className="flex min-h-[280px] flex-1 items-center justify-center bg-ink/[0.025] p-6 text-sm text-ink/55"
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
            <p className="border-t border-ink/10 px-4 py-2 text-xs font-medium">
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
        </div>
        {selectedRoute && (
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
        )}
      </section>
    </main>
  )
}
