import type { Route, TripResponse } from '../../api/types'
import { duration, number } from '../../lib/formatting'
import { Warnings } from '../../components/Warnings'

function RouteSummary({
  route,
  selected,
  onSelect,
}: {
  route: Route
  selected: boolean
  onSelect: () => void
}) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onSelect}
      className={`w-full rounded-xl border p-4 text-left transition-colors ${selected ? 'border-ink bg-ink/[0.025]' : 'border-ink/15 hover:border-ink/40'}`}
    >
      <span className="flex items-center justify-between gap-2">
        <span className="flex items-center gap-2 text-sm font-medium">
          <span
            aria-hidden="true"
            className={`h-2 w-2 rounded-full border border-ink ${selected ? 'bg-ink' : 'bg-transparent'}`}
          />
          Route {route.id}
        </span>
        {route.is_recommended && (
          <span className="rounded-full bg-ink px-2 py-1 text-[10px] font-medium text-paper">
            Recommended
          </span>
        )}
      </span>
      <span className="mt-3 flex items-baseline gap-2 tabular-nums">
        <span className="text-xl font-medium tracking-tight">
          {duration(route.duration_hours)}
        </span>
        <span className="text-xs text-ink/55">
          {number(route.distance_miles)} mi
        </span>
      </span>
      <span className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-xs tabular-nums">
        <span className="text-ink/55">Severe miles</span>
        <span className="text-right">{number(route.severe_miles)}</span>
        <span className="text-ink/55">High miles</span>
        <span className="text-right">{number(route.high_miles)}</span>
        <span className="text-ink/55">Average risk</span>
        <span className="text-right">{number(route.average_risk, 2)}</span>
        <span className="text-ink/55">Uncovered miles</span>
        <span className="text-right">{number(route.uncovered_miles)}</span>
      </span>
      {!route.is_eligible && (
        <span className="mt-3 block text-xs text-ink/60">
          Incomplete weather. Ineligible for recommendation.
        </span>
      )}
    </button>
  )
}

export function RouteList({
  result,
  selectedId,
  onSelect,
  previous,
}: {
  result: TripResponse
  selectedId: number | null
  onSelect: (id: number) => void
  previous: boolean
}) {
  return (
    <section
      aria-labelledby="route-list-heading"
      className="space-y-3 border-t border-ink/10 pt-6"
    >
      <div className="flex items-center justify-between">
        <h2
          id="route-list-heading"
          className="text-lg font-medium tracking-tight"
        >
          Route comparison
        </h2>
        <span className="text-xs text-ink/50">
          {result.routes.length} found
        </span>
      </div>
      {previous && <p className="text-xs font-medium">Previous assessment</p>}
      <Warnings warnings={result.warnings} />
      {result.recommended_route_id === null && (
        <p className="text-xs text-ink/60">
          No route recommended. Inspect the available results.
        </p>
      )}
      {result.routes.map((route) => (
        <RouteSummary
          key={route.id}
          route={route}
          selected={route.id === selectedId}
          onSelect={() => onSelect(route.id)}
        />
      ))}
      {result.routes.length === 0 && (
        <p className="text-sm text-ink/60">
          No routes returned. Try another origin or destination.
        </p>
      )}
    </section>
  )
}
