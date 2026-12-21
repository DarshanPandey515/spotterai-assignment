import { request } from './client'
import type {
  Capabilities,
  CorridorRequest,
  CorridorResponse,
  TripRequest,
  TripResponse,
} from './types'

export const getHealth = (signal: AbortSignal) =>
  request<{ status: string }>('/health/', { signal, timeout: 5000 })
export const getCapabilities = (signal: AbortSignal) =>
  request<Capabilities>('/api/capabilities/', { signal })
export const assessTrip = (body: TripRequest, signal: AbortSignal) =>
  request<TripResponse>('/api/trips/', { body, signal })
export const getCorridor = (body: CorridorRequest, signal: AbortSignal) =>
  request<CorridorResponse>('/api/corridor/', { body, signal })
