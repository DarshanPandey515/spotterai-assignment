import type { Capabilities, TripRequest } from '../../api/types'
import { departureISO, forecastLastSlot } from '../../lib/dates'

export interface TripFormValues {
  origin: string
  destination: string
  departure: string
  load: string
  interval: string
}

export function validateTrip(
  values: TripFormValues,
  capabilities: Capabilities | null,
) {
  const fields: Record<string, string> = {}
  if (!values.origin.trim()) fields.origin = 'Enter an origin.'
  if (!values.destination.trim()) fields.destination = 'Enter a destination.'
  const departure = departureISO(values.departure)
  if (!departure) fields.departure_at = 'Enter a departure date and time.'
  if (departure && capabilities) {
    const instant = new Date(departure).getTime()
    if (
      instant <
      Date.now() - capabilities.limits.departure_grace_seconds * 1000
    )
      fields.departure_at = 'Choose a recent or future departure.'
    if (instant > forecastLastSlot(capabilities.trip_forecast_days).getTime())
      fields.departure_at = 'Departure is beyond the forecast window.'
  }
  const load = Number(values.load)
  if (
    !values.load.trim() ||
    !Number.isFinite(load) ||
    load < 0 ||
    (capabilities && load > capabilities.limits.max_load_lb)
  )
    fields.load_lb = 'Enter a load within the allowed range.'
  const interval = Number(values.interval)
  if (
    !Number.isFinite(interval) ||
    interval <= 0 ||
    (capabilities && !capabilities.sampling_intervals_miles.includes(interval))
  )
    fields.interval_miles = 'Choose a sampling interval.'
  const request: TripRequest | null = Object.keys(fields).length
    ? null
    : {
        origin: values.origin.trim(),
        destination: values.destination.trim(),
        departure_at: departure!,
        load_lb: load,
        interval_miles: interval,
      }
  return { fields, request }
}
