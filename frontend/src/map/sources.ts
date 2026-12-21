import type { FeatureCollection, LineString, Point } from 'geojson'
import type { Route } from '../api/types'

export const emptyPoints: FeatureCollection<Point> = {
  type: 'FeatureCollection',
  features: [],
}
export const emptyLines: FeatureCollection<LineString> = {
  type: 'FeatureCollection',
  features: [],
}

export function routeFeatures(
  routes: Route[],
  selectedId: number | null,
): FeatureCollection<LineString> {
  return {
    type: 'FeatureCollection',
    features: routes.map((route) => ({
      type: 'Feature',
      id: route.id,
      geometry: route.geometry,
      properties: {
        routeId: route.id,
        eligible: route.is_eligible,
        recommended: route.is_recommended,
        selected: route.id === selectedId,
      },
    })),
  }
}

export function checkpointFeatures(
  routes: Route[],
  selectedId: number | null,
): FeatureCollection<Point> {
  return {
    type: 'FeatureCollection',
    features: routes.flatMap((route) =>
      route.checkpoints.map((checkpoint, index) => ({
        type: 'Feature' as const,
        id: `${route.id}-${index}`,
        geometry: { type: 'Point' as const, coordinates: checkpoint.location },
        properties: {
          routeId: route.id,
          index,
          risk: checkpoint.risk,
          selected: route.id === selectedId,
        },
      })),
    ),
  }
}
