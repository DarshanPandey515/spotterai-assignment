import type { LineString } from 'geojson'

export type Risk = 'low' | 'moderate' | 'high' | 'severe' | 'no_travel'
export interface Warning {
  code: string
  message: string
}
export interface Checkpoint {
  eta: string
  location: [number, number]
  distance_miles: number
  wind_mph: number | null
  rain_in_hr: number | null
  snow_in_hr: number | null
  risk: Risk | null
}
export interface Route {
  id: number
  rank: number
  distance_miles: number
  duration_hours: number
  severe_miles: number
  high_miles: number
  average_risk: number | null
  covered_miles: number
  uncovered_miles: number
  is_eligible: boolean
  is_recommended: boolean
  geometry: LineString
  checkpoints: Checkpoint[]
}
export interface TripRequest {
  origin: string
  destination: string
  departure_at: string
  load_lb: number
  interval_miles: number
}
export interface TripResponse {
  routes: Route[]
  recommended_route_id: number | null
  warnings: Warning[]
}
export interface CorridorRequest {
  geometry: LineString
  load_lb: number
  offset_km: number
  spacing_km: number
}
export interface CorridorFrame {
  hour: number
  timestamp: string
  risks: (Risk | null)[]
}
export interface CorridorResponse {
  forecast_start_at: string
  forecast_end_at: string
  grid_spacing_km: number
  points: { id: number; location: [number, number] }[]
  frames: CorridorFrame[]
  warnings: Warning[]
}
export interface Capabilities {
  sampling_intervals_miles: number[]
  risk_legend: { code: Risk; label: string }[]
  units: Record<string, string>
  trip_forecast_days: number
  corridor_hours: number
  limits: {
    max_load_lb: number
    departure_grace_seconds: number
    spacing_km: { min: number; max: number; default: number }
    offset_km: { min: number; max: number; default: number }
    max_coordinates: number
    max_corridor_points: number
  }
}
export interface ErrorBody {
  code: string
  message: string
  fields: Record<string, string[] | string>
}
