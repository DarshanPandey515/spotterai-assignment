import type {
  Capabilities,
  CorridorResponse,
  TripResponse,
} from '../../api/types'

export const capabilities: Capabilities = {
  sampling_intervals_miles: [10, 25, 50],
  risk_legend: [
    { code: 'low', label: 'Low' },
    { code: 'moderate', label: 'Moderate' },
    { code: 'high', label: 'High' },
    { code: 'severe', label: 'Severe' },
    { code: 'no_travel', label: 'No Travel' },
  ],
  units: { distance: 'miles', time: 'UTC' },
  trip_forecast_days: 16,
  corridor_hours: 48,
  limits: {
    max_load_lb: 150000,
    departure_grace_seconds: 300,
    spacing_km: { min: 25, max: 100, default: 50 },
    offset_km: { min: 0, max: 50, default: 25 },
    max_coordinates: 10000,
    max_corridor_points: 300,
  },
}

export const trip: TripResponse = {
  recommended_route_id: 1,
  warnings: [],
  routes: [0, 1, 2].map((offset) => ({
    id: offset + 1,
    rank: offset + 1,
    distance_miles: 1000 + offset * 50,
    duration_hours: 15 + offset,
    severe_miles: 0,
    high_miles: offset,
    average_risk: offset + 1,
    covered_miles: 1000 + offset * 50,
    uncovered_miles: 0,
    is_eligible: true,
    is_recommended: offset === 0,
    geometry: {
      type: 'LineString',
      coordinates: [
        [-87.6, 41.8],
        [-96, 41 + offset * 3],
        [-104.9, 39.7],
      ],
    },
    checkpoints: [0, 1].map((index) => ({
      eta: `2030-01-01T${index ? '15' : '14'}:00:00Z`,
      location: index ? [-104.9, 39.7] : [-87.6, 41.8],
      distance_miles: index * (1000 + offset * 50),
      wind_mph: 10,
      rain_in_hr: 0,
      snow_in_hr: 0,
      risk: 'low',
    })),
  })),
}

export const corridor: CorridorResponse = {
  forecast_start_at: '2030-01-01T14:00:00Z',
  forecast_end_at: '2030-01-03T14:00:00Z',
  grid_spacing_km: 50,
  points: [
    { id: 0, location: [-96, 41] },
    { id: 1, location: [-95, 41] },
  ],
  frames: Array.from({ length: 49 }, (_, hour) => ({
    hour,
    timestamp: new Date(Date.UTC(2030, 0, 1, 14 + hour)).toISOString(),
    risks: [hour > 20 ? 'severe' : 'low', null],
  })),
  warnings: [],
}
