import { act, render, renderHook, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import { RouteList } from '../features/routes/RouteList'
import { validateTrip } from '../features/trip/validation'
import { localDateTime } from '../lib/dates'
import { useTrip } from '../features/trip/useTrip'
import { capabilities, trip } from './fixtures/api'

it('converts the browser departure to an offset-aware ISO timestamp', () => {
  const date = new Date(Date.now() + 3600000)
  const values = {
    origin: ' Chicago ',
    destination: ' Denver ',
    departure: localDateTime(date),
    load: '40000',
    interval: '25',
  }
  const result = validateTrip(values, capabilities)
  expect(result.fields).toEqual({})
  expect(result.request?.departure_at).toBe(
    new Date(values.departure).toISOString(),
  )
  expect(result.request?.origin).toBe('Chicago')
  expect(
    validateTrip({ ...values, load: '150001' }, capabilities).fields.load_lb,
  ).toBeTruthy()
  expect(
    validateTrip(
      { ...values, departure: localDateTime(new Date(Date.now() - 3600000)) },
      capabilities,
    ).fields.departure_at,
  ).toBeTruthy()
})

it('shows fewer routes and no recommendation without inventing another', () => {
  render(
    <RouteList
      result={{
        routes: trip.routes.slice(0, 1).map((route) => ({
          ...route,
          is_recommended: false,
          average_risk: null,
          is_eligible: false,
        })),
        recommended_route_id: null,
        warnings: [{ code: 'route_shortfall', message: 'One route found.' }],
      }}
      selectedId={1}
      onSelect={() => {}}
      previous={false}
    />,
  )
  expect(screen.getByText('1 found')).toBeInTheDocument()
  expect(screen.getByText(/No route recommended/)).toBeInTheDocument()
  expect(screen.getByText('Unavailable')).toBeInTheDocument()
  expect(screen.queryByText('Route 2')).not.toBeInTheDocument()
})

it('rejects late trip responses after a newer submission', async () => {
  const pending: ((response: Response) => void)[] = []
  vi.stubGlobal(
    'fetch',
    vi
      .fn()
      .mockImplementation(
        () => new Promise((resolve) => pending.push(resolve)),
      ),
  )
  const { result, unmount } = renderHook(useTrip)
  const input = {
    origin: 'A',
    destination: 'B',
    departure_at: new Date().toISOString(),
    load_lb: 1,
    interval_miles: 25,
  }
  let first!: Promise<void>
  let second!: Promise<void>
  act(() => {
    first = result.current.submit(input)
  })
  act(() => {
    second = result.current.submit({ ...input, destination: 'C' })
  })
  await act(async () => {
    pending[1](new Response(JSON.stringify(trip)))
    await second
  })
  await act(async () => {
    pending[0](new Response(JSON.stringify({ ...trip, routes: [] })))
    await first
  })
  expect(result.current.assessment?.input.destination).toBe('C')
  expect(result.current.assessment?.result.routes).toHaveLength(3)
  unmount()
  vi.unstubAllGlobals()
})
