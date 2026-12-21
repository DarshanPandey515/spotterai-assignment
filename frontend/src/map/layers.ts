import type { Map } from 'maplibre-gl'
import { emptyLines, emptyPoints } from './sources'
import { riskColor } from './riskStyles'

export function installLayers(map: Map) {
  map.addSource('routes', { type: 'geojson', data: emptyLines })
  map.addSource('checkpoints', { type: 'geojson', data: emptyPoints })
  map.addSource('corridor', { type: 'geojson', data: emptyPoints })
  map.addLayer({
    id: 'corridor-halo',
    type: 'circle',
    source: 'corridor',
    filter: ['!=', ['get', 'risk'], null],
    paint: {
      'circle-radius': [
        'interpolate',
        ['linear'],
        ['zoom'],
        3,
        10,
        7,
        32,
        11,
        72,
      ],
      'circle-color': riskColor,
      'circle-opacity': 0.3,
      'circle-blur': 0.5,
      'circle-color-transition': { duration: 0 },
      'circle-opacity-transition': { duration: 0 },
    },
  })
  map.addLayer({
    id: 'corridor-missing',
    type: 'circle',
    source: 'corridor',
    filter: ['==', ['get', 'risk'], null],
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 3, 4, 9, 9],
      'circle-opacity': 0,
      'circle-stroke-width': 1.5,
      'circle-stroke-color': '#737373',
      'circle-stroke-opacity': 0.7,
    },
  })
  map.addLayer({
    id: 'routes-ineligible',
    type: 'line',
    source: 'routes',
    filter: ['==', ['get', 'eligible'], false],
    paint: {
      'line-color': '#737373',
      'line-width': 3,
      'line-dasharray': [2, 2],
      'line-opacity': 0.5,
    },
  })
  map.addLayer({
    id: 'routes-alternatives',
    type: 'line',
    source: 'routes',
    filter: [
      'all',
      ['==', ['get', 'eligible'], true],
      ['==', ['get', 'recommended'], false],
      ['==', ['get', 'selected'], false],
    ],
    paint: {
      'line-color': '#737373',
      'line-width': 2.5,
      'line-dasharray': [3, 2],
    },
  })
  map.addLayer({
    id: 'routes-selected',
    type: 'line',
    source: 'routes',
    filter: [
      'all',
      ['==', ['get', 'eligible'], true],
      ['==', ['get', 'selected'], true],
      ['==', ['get', 'recommended'], false],
    ],
    layout: { 'line-join': 'round', 'line-cap': 'round' },
    paint: { 'line-color': '#0a0a0a', 'line-width': 4 },
  })
  map.addLayer({
    id: 'routes-recommended',
    type: 'line',
    source: 'routes',
    filter: [
      'all',
      ['==', ['get', 'eligible'], true],
      ['==', ['get', 'recommended'], true],
    ],
    layout: { 'line-join': 'round', 'line-cap': 'round' },
    paint: { 'line-color': '#0a0a0a', 'line-width': 5.5 },
  })
  map.addLayer({
    id: 'routes-hit',
    type: 'line',
    source: 'routes',
    paint: { 'line-width': 18, 'line-opacity': 0 },
  })
  map.addLayer({
    id: 'checkpoints',
    type: 'circle',
    source: 'checkpoints',
    paint: {
      'circle-radius': ['case', ['get', 'selected'], 4.5, 2.5],
      'circle-color': riskColor,
      'circle-stroke-color': '#0a0a0a',
      'circle-stroke-width': ['case', ['get', 'selected'], 1.2, 0.5],
      'circle-opacity': ['case', ['get', 'selected'], 1, 0.55],
    },
  })
}
