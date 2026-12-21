import {
  act,
  fireEvent,
  render,
  renderHook,
  screen,
  waitFor,
} from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import type { CorridorResponse } from '../api/types'
import { ForecastPanel } from '../features/forecast/ForecastPanel'
import { prepareFrames } from '../features/forecast/frames'
import { useCorridor } from '../features/forecast/useCorridor'
import { capabilities, corridor, trip } from './fixtures/api'

const reply = (data: CorridorResponse) => new Response(JSON.stringify(data))
afterEach(() => vi.unstubAllGlobals())

it('prepares all 49 timestamped frames without dropping missing data', () => {
  const frames = prepareFrames(corridor)
  expect([...frames.keys()]).toEqual(Array.from({ length: 49 }, (_, i) => i))
  expect(
    frames.get(0)?.features.map(({ properties }) => properties?.risk),
  ).toEqual(['low', null])
  expect(
    frames.get(48)?.features.map(({ properties }) => properties?.risk),
  ).toEqual(['severe', null])
  expect(
    frames
      .get(48)
      ?.features.map(({ id, geometry }) => [id, geometry.coordinates]),
  ).toEqual(corridor.points.map(({ id, location }) => [id, location]))
})

it('updates the map and timestamp from loaded frames with no new HTTP calls', async () => {
  const fetcher = vi
    .fn()
    .mockImplementation(() => Promise.resolve(reply(corridor)))
  vi.stubGlobal('fetch', fetcher)
  const onFrame = vi.fn()
  render(
    <ForecastPanel
      route={trip.routes[0]}
      generation={1}
      load={40000}
      capabilities={capabilities}
      onFrame={onFrame}
    />,
  )
  const slider = screen.getByRole('slider', { name: 'Forecast hour' })
  expect(slider).toBeDisabled()
  await waitFor(() => expect(slider).toBeEnabled())
  expect(JSON.parse(fetcher.mock.calls[0][1].body)).toEqual({
    geometry: trip.routes[0].geometry,
    load_lb: 40000,
    spacing_km: 50,
    offset_km: 25,
  })
  fireEvent.change(slider, { target: { value: '48' } })
  await waitFor(() =>
    expect(onFrame).toHaveBeenLastCalledWith(prepareFrames(corridor).get(48)),
  )
  expect(slider).toHaveAttribute(
    'aria-valuetext',
    expect.stringContaining('48 hours'),
  )
  expect(screen.getByText(/1 of 2 locations unavailable/)).toBeInTheDocument()
  expect(fetcher).toHaveBeenCalledTimes(1)
})

it('isolates late results, reuses selected routes, and clears cache for a new trip', async () => {
  const pending: ((response: Response) => void)[] = []
  const fetcher = vi
    .fn()
    .mockImplementation(() => new Promise((resolve) => pending.push(resolve)))
  vi.stubGlobal('fetch', fetcher)
  const { result, rerender } = renderHook(
    ({ route, generation }) =>
      useCorridor(route, generation, 30000, capabilities),
    { initialProps: { route: trip.routes[0], generation: 1 } },
  )
  await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1))
  rerender({ route: trip.routes[1], generation: 1 })
  await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2))
  const alternate = { ...corridor, grid_spacing_km: 75 }
  await act(async () => pending[1](reply(alternate)))
  await act(async () => pending[0](reply(corridor)))
  expect(result.current.data).toEqual(alternate)
  rerender({ route: trip.routes[0], generation: 1 })
  await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(3))
  await act(async () => pending[2](reply(corridor)))
  rerender({ route: trip.routes[1], generation: 1 })
  await waitFor(() => expect(result.current.data).toEqual(alternate))
  expect(fetcher).toHaveBeenCalledTimes(3)
  rerender({ route: trip.routes[1], generation: 2 })
  await waitFor(() => expect(fetcher).toHaveBeenCalledTimes(4))
  expect(result.current.data).toBeUndefined()
})

it('keeps route failures local and retries only when requested', async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: {
            code: 'weather_unavailable',
            message: 'Weather unavailable',
            fields: {},
          },
        }),
        { status: 502 },
      ),
    )
    .mockResolvedValueOnce(reply(corridor))
  vi.stubGlobal('fetch', fetcher)
  render(
    <ForecastPanel
      route={trip.routes[0]}
      generation={1}
      load={40000}
      capabilities={capabilities}
      onFrame={vi.fn()}
    />,
  )
  expect(await screen.findByRole('alert')).toHaveTextContent(
    'Weather unavailable',
  )
  expect(screen.getByText(/Route 1/)).toBeInTheDocument()
  expect(fetcher).toHaveBeenCalledTimes(1)
  fireEvent.click(screen.getByRole('button', { name: 'Retry weather' }))
  await waitFor(() => expect(screen.getByRole('slider')).toBeEnabled())
  expect(fetcher).toHaveBeenCalledTimes(2)
})
