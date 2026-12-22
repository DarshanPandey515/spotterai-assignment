import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import type { Capabilities, TripRequest } from '../../api/types'
import type { ApiError } from '../../api/client'
import { forecastLastSlot, localDateTime } from '../../lib/dates'
import { DepartureField } from './DepartureField'
import { validateTrip } from './validation'
import { MorphStatusButton } from '../../components/evil-buttons/morph-status-button'

const inputClass =
  'h-9 w-full rounded-lg border border-ink/15 bg-paper px-2.5 py-1.5 text-sm shadow-none outline-none transition-colors hover:border-transparent focus:border-transparent active:border-transparent hover:bg-ink/[0.025] focus-visible:bg-ink/5 focus-visible:outline-none disabled:opacity-50'

export function TripForm({
  capabilities,
  blocked,
  pending,
  error,
  resultGeneration,
  onSubmit,
}: {
  capabilities: Capabilities | null
  blocked: boolean
  pending: boolean
  error: ApiError | null
  resultGeneration?: number
  onSubmit: (input: TripRequest) => void
}) {
  const [acknowledgedResult, setAcknowledgedResult] = useState<
    number | undefined
  >(undefined)
  const [calendarNow] = useState(() => Date.now())
  const form = useRef<HTMLFormElement>(null)
  const [values, setValues] = useState(() => ({
    origin: '',
    destination: '',
    departure: localDateTime(new Date(Date.now() + 3600000)),
    load: '',
    interval: '25',
  }))
  const [localErrors, setLocalErrors] = useState<Record<string, string>>({})
  const serverErrors = error?.fields ?? {}
  const fields = { ...serverErrors, ...localErrors }
  const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone

  useEffect(() => {
    if (error && Object.keys(error.fields).length)
      form.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus()
  }, [error])

  useEffect(() => {
    if (resultGeneration === undefined) return
    const timeout = window.setTimeout(
      () => setAcknowledgedResult(resultGeneration),
      1800,
    )
    return () => window.clearTimeout(timeout)
  }, [resultGeneration])

  function submit(event: FormEvent) {
    event.preventDefault()
    if (blocked || pending) return
    const result = validateTrip(values, capabilities)
    setLocalErrors(result.fields)
    if (result.request) onSubmit(result.request)
    else
      window.requestAnimationFrame(() =>
        form.current
          ?.querySelector<HTMLElement>('[aria-invalid="true"]')
          ?.focus(),
      )
  }

  const controls = [
    {
      name: 'origin',
      key: 'origin',
      label: 'Origin',
      type: 'text',
      placeholder: 'City or address',
    },
    {
      name: 'destination',
      key: 'destination',
      label: 'Destination',
      type: 'text',
      placeholder: 'City or address',
    },
    {
      name: 'departure_at',
      key: 'departure',
      label: 'Departure',
      type: 'datetime-local',
      placeholder: '',
    },
    {
      name: 'load_lb',
      key: 'load',
      label: 'Load (lb)',
      type: 'number',
      placeholder: 'Weight',
    },
  ] as const

  return (
    <form
      ref={form}
      onSubmit={submit}
      noValidate
      className="grid grid-cols-2 gap-x-3 gap-y-3"
    >
      {controls.map((control) => (
        <div
          key={control.name}
          className={
            control.name === 'load_lb' ? 'min-w-0' : 'col-span-2 min-w-0'
          }
        >
          <label
            htmlFor={control.name}
            className="mb-1 block text-xs font-medium text-ink/70"
          >
            {control.label}
          </label>
          {control.name === 'departure_at' ? (
            <DepartureField
              value={values.departure}
              onChange={(departure) => setValues({ ...values, departure })}
              className={inputClass}
              invalid={Boolean(fields.departure_at)}
              describedBy={
                fields.departure_at
                  ? 'departure_at-error departure-zone'
                  : 'departure-zone'
              }
              minDate={
                capabilities
                  ? new Date(
                      calendarNow -
                        capabilities.limits.departure_grace_seconds * 1000,
                    )
                  : undefined
              }
              maxDate={
                capabilities
                  ? forecastLastSlot(capabilities.trip_forecast_days)
                  : undefined
              }
            />
          ) : (
            <input
              id={control.name}
              name={control.name}
              type={control.type}
              placeholder={control.placeholder}
              min={control.type === 'number' ? 0 : undefined}
              max={
                control.type === 'number'
                  ? capabilities?.limits.max_load_lb
                  : undefined
              }
              step={control.type === 'number' ? 'any' : undefined}
              value={values[control.key]}
              onChange={(event) =>
                setValues({ ...values, [control.key]: event.target.value })
              }
              aria-invalid={Boolean(fields[control.name])}
              aria-describedby={
                fields[control.name] ? `${control.name}-error` : undefined
              }
              className={inputClass}
            />
          )}
          {fields[control.name] && (
            <p
              id={`${control.name}-error`}
              className="mt-1 text-xs font-medium"
            >
              {Array.isArray(fields[control.name])
                ? (fields[control.name] as string[]).join(' ')
                : fields[control.name]}
            </p>
          )}
          {control.name === 'departure_at' && (
            <p id="departure-zone" className="mt-1 text-[10px] text-ink/50">
              {timezone}
            </p>
          )}
        </div>
      ))}
      <div className="min-w-0">
        <label
          htmlFor="interval_miles"
          className="mb-1 block text-xs font-medium text-ink/70"
        >
          Weather sampling
        </label>
        <select
          id="interval_miles"
          className={inputClass}
          value={values.interval}
          onChange={(event) =>
            setValues({ ...values, interval: event.target.value })
          }
          aria-invalid={Boolean(fields.interval_miles)}
          aria-describedby={
            fields.interval_miles ? 'interval-error' : undefined
          }
        >
          {(capabilities?.sampling_intervals_miles ?? [10, 25, 50]).map(
            (interval) => (
              <option key={interval} value={interval}>
                {interval} miles
              </option>
            ),
          )}
        </select>
        {fields.interval_miles && (
          <p id="interval-error" className="mt-1 text-xs">
            {fields.interval_miles}
          </p>
        )}
      </div>
      <MorphStatusButton
        className="col-span-2 justify-self-start"
        type="submit"
        disabled={blocked}
        status={
          pending
            ? 'loading'
            : error
              ? 'error'
              : resultGeneration !== acknowledgedResult
                ? 'success'
                : 'idle'
        }
        loadingLabel="Comparing routes…"
        successLabel="Routes ready"
        errorLabel="Compare again"
      >
        Compare routes
      </MorphStatusButton>
    </form>
  )
}
