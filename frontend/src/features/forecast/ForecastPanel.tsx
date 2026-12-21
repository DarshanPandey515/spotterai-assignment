import { useEffect, useMemo, useRef, useState } from 'react'
import type { Capabilities, CorridorResponse, Route } from '../../api/types'
import type { MapHandle } from '../../map/RouteMap'
import { emptyPoints } from '../../map/sources'
import { riskColors } from '../../map/riskStyles'
import { riskLabels } from '../../lib/formatting'
import { utcTime } from '../../lib/dates'
import { Warnings } from '../../components/Warnings'
import { useCorridor } from './useCorridor'
import { prepareFrames } from './frames'

export function ForecastPanel({
  route,
  generation,
  load,
  capabilities,
  onFrame,
}: {
  route: Route | undefined
  generation: number
  load: number
  capabilities: Capabilities | null
  onFrame: MapHandle['setFrame']
}) {
  const corridor = useCorridor(route, generation, load, capabilities)
  const [selection, setSelection] = useState<{
    data: CorridorResponse
    hour: number
  } | null>(null)
  const hour = selection?.data === corridor.data ? (selection?.hour ?? 0) : 0
  const frames = useMemo(
    () => (corridor.data ? prepareFrames(corridor.data) : null),
    [corridor.data],
  )
  const raf = useRef<number | null>(null)
  const selectedFrame = corridor.data?.frames.find(
    (frame) => frame.hour === hour,
  )
  const missing =
    selectedFrame?.risks.filter((risk) => risk === null).length ?? 0

  useEffect(() => {
    if (raf.current !== null) cancelAnimationFrame(raf.current)
    raf.current = requestAnimationFrame(() => {
      onFrame(frames?.get(hour) ?? emptyPoints)
      raf.current = null
    })
    return () => {
      if (raf.current !== null) cancelAnimationFrame(raf.current)
    }
  }, [frames, hour, onFrame])

  useEffect(
    () => () => {
      onFrame(emptyPoints)
    },
    [onFrame],
  )

  const legend =
    capabilities?.risk_legend ??
    Object.entries(riskLabels).map(([code, label]) => ({
      code: code as keyof typeof riskColors,
      label,
    }))

  return (
    <section
      aria-labelledby="forecast-heading"
      className="rounded-xl border border-ink/10 bg-paper p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 id="forecast-heading" className="text-sm font-medium">
            Corridor weather
          </h2>
          <p className="mt-1 text-xs text-ink/55">
            {route
              ? `Route ${route.id} · sampled risk`
              : 'Select a route to explore weather'}
          </p>
        </div>
        <output aria-live="off" className="text-xs tabular-nums text-ink/70">
          {selectedFrame
            ? utcTime(selectedFrame.timestamp)
            : 'Current forecast hour through +48h'}
        </output>
      </div>
      <div className="mt-5 flex items-center gap-3">
        <label
          htmlFor="forecast-hour"
          className="shrink-0 text-xs tabular-nums"
        >
          +{hour}h
        </label>
        <input
          id="forecast-hour"
          type="range"
          min={0}
          max={48}
          step={1}
          value={hour}
          disabled={!corridor.data}
          onChange={(event) => {
            if (corridor.data)
              setSelection({
                data: corridor.data,
                hour: Number(event.target.value),
              })
          }}
          aria-label="Forecast hour"
          aria-valuetext={
            selectedFrame
              ? `${hour} hours, ${utcTime(selectedFrame.timestamp)}`
              : 'Forecast unavailable'
          }
          className="h-6 w-full cursor-pointer accent-ink disabled:cursor-not-allowed disabled:opacity-30"
        />
        <span className="text-xs text-ink/55">48h</span>
      </div>
      {corridor.pending && (
        <p role="status" className="mt-3 text-xs text-ink/60">
          {corridor.slow
            ? 'Taking longer than usual. Routes are ready to inspect.'
            : 'Loading corridor weather…'}
        </p>
      )}
      {corridor.error && (
        <div role="alert" className="mt-3 border-l-2 border-ink pl-3 text-xs">
          <p>{corridor.error}</p>
          <button
            onClick={corridor.retry}
            className="mt-2 underline underline-offset-4"
          >
            Retry weather
          </button>
        </div>
      )}
      {corridor.data && (
        <div className="mt-3 space-y-2">
          <Warnings warnings={corridor.data.warnings} />
          {missing > 0 && (
            <p className="text-xs text-ink/60">
              {missing} of {corridor.data.points.length} locations unavailable
              at this hour.
            </p>
          )}
        </div>
      )}
      <ul
        aria-label="Risk legend"
        className="mt-5 flex flex-wrap gap-x-4 gap-y-2 text-[11px] text-ink/65"
      >
        {legend.map(({ code, label }) => (
          <li key={code} className="flex items-center gap-1.5">
            <span
              aria-hidden="true"
              style={{ backgroundColor: riskColors[code] }}
              className="h-2.5 w-2.5 rounded-full border border-ink/20"
            />
            {label}
          </li>
        ))}
        <li className="flex items-center gap-1.5">
          <span
            aria-hidden="true"
            className="h-2.5 w-2.5 rounded-full border border-mute"
          />
          Unavailable
        </li>
      </ul>
      <div className="mt-4 flex flex-wrap justify-between gap-2 border-t border-ink/10 pt-3 text-[11px] leading-relaxed text-ink/55">
        <p>Corridor time is independent of checkpoint ETAs.</p>
        <a
          href="https://open-meteo.com/"
          target="_blank"
          rel="noreferrer"
          className="underline underline-offset-2"
        >
          Weather data by Open-Meteo.com
        </a>
      </div>
    </section>
  )
}
