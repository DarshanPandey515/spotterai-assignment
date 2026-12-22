import type { Checkpoint, Route } from '../../api/types'
import { number, riskLabels } from '../../lib/formatting'
import { utcTime } from '../../lib/dates'

export function CheckpointDetails({
  checkpoint,
  index,
}: {
  checkpoint: Checkpoint
  index: number
}) {
  return (
    <div className="grid gap-2 text-xs sm:grid-cols-2">
      <p className="font-medium">
        Checkpoint {index + 1} · {number(checkpoint.distance_miles)} mi
      </p>
      <p>{utcTime(checkpoint.eta)}</p>
      <p>
        Risk:{' '}
        {checkpoint.risk === null ? 'Unavailable' : riskLabels[checkpoint.risk]}
      </p>
      <p>Wind: {number(checkpoint.wind_mph)} mph</p>
      <p>Rain: {number(checkpoint.rain_in_hr, 3)} in/hr</p>
      <p>Snow: {number(checkpoint.snow_in_hr, 3)} in/hr</p>
    </div>
  )
}

export function Checkpoints({
  route,
  selected,
  onSelect,
}: {
  route: Route
  selected: number | null
  onSelect: (index: number) => void
}) {
  return (
    <details
      className="shrink-0 rounded-xl border border-ink/10 bg-paper px-4 py-3"
      open={selected !== null}
    >
      <summary className="text-sm font-medium">
        Route {route.id} checkpoints{' '}
        <span className="ml-1 text-ink/45">({route.checkpoints.length})</span>
      </summary>
      {selected !== null && route.checkpoints[selected] && (
        <div aria-live="polite" className="mt-4 border-t border-ink/10 pt-4">
          <CheckpointDetails
            checkpoint={route.checkpoints[selected]}
            index={selected}
          />
        </div>
      )}
      <div className="mt-4 max-h-60 overflow-auto">
        <table className="w-full text-left text-xs tabular-nums">
          <caption className="sr-only">
            Checkpoint arrival times and weather risk
          </caption>
          <thead className="sticky top-0 bg-paper text-ink/55">
            <tr>
              <th className="pb-2 font-normal">Miles</th>
              <th className="pb-2 font-normal">ETA (UTC)</th>
              <th className="pb-2 font-normal">Risk</th>
            </tr>
          </thead>
          <tbody>
            {route.checkpoints.map((checkpoint, index) => (
              <tr key={index} className="border-t border-ink/5">
                <td className="py-2">
                  <button
                    className="underline underline-offset-4"
                    onClick={() => onSelect(index)}
                    aria-label={`Inspect checkpoint ${index + 1}`}
                  >
                    {number(checkpoint.distance_miles)}
                  </button>
                </td>
                <td className="py-2">
                  {utcTime(checkpoint.eta).replace(' UTC', '')}
                </td>
                <td className="py-2">
                  {checkpoint.risk === null
                    ? 'Unavailable'
                    : riskLabels[checkpoint.risk]}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}
