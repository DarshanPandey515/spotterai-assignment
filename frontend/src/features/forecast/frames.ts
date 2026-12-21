import type { FeatureCollection, Point } from 'geojson'
import type { CorridorResponse } from '../../api/types'

export function prepareFrames(
  corridor: CorridorResponse,
): Map<number, FeatureCollection<Point>> {
  return new Map(
    corridor.frames.map((frame) => [
      frame.hour,
      {
        type: 'FeatureCollection',
        features: corridor.points.map((point, index) => ({
          type: 'Feature',
          id: point.id,
          geometry: { type: 'Point', coordinates: point.location },
          properties: { risk: frame.risks[index] ?? null },
        })),
      },
    ]),
  )
}
