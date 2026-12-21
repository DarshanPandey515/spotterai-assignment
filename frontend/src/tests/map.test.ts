import { expect, it, vi } from 'vitest'
import { installLayers } from '../map/layers'
import { checkpointFeatures, routeFeatures } from '../map/sources'
import { trip } from './fixtures/api'
import type { Map } from 'maplibre-gl'

it('preserves longitude-latitude coordinates and all route checkpoints', () => {
  const routes = routeFeatures(trip.routes, 2)
  expect(routes.features[1].geometry).toEqual(trip.routes[1].geometry)
  expect(routes.features[1].properties?.selected).toBe(true)
  expect(routes.features[0].properties?.recommended).toBe(true)
  const checkpoints = checkpointFeatures(trip.routes, 2)
  expect(checkpoints.features).toHaveLength(6)
  expect(checkpoints.features[2].geometry.coordinates).toEqual([-87.6, 41.8])
})

it('uses categorical halos and a separate null-risk layer', () => {
  const addLayer = vi.fn()
  installLayers({ addSource: vi.fn(), addLayer } as unknown as Map)
  const layers = addLayer.mock.calls.map(([layer]) => layer)
  const halo = layers.find((layer) => layer.id === 'corridor-halo')
  expect(halo.type).toBe('circle')
  expect(halo.paint['circle-color'][0]).toBe('match')
  expect(halo.paint['circle-opacity']).toBe(0.3)
  expect(
    layers.find((layer) => layer.id === 'corridor-missing').filter,
  ).toEqual(['==', ['get', 'risk'], null])
  expect(
    layers.find((layer) => layer.id === 'routes-ineligible').paint[
      'line-opacity'
    ],
  ).toBe(0.5)
})
