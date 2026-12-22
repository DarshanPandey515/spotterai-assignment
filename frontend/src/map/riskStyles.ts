import type { ExpressionSpecification } from 'maplibre-gl'
import type { Risk } from '../api/types'

export const riskColors: Record<Risk, string> = {
  low: 'rgb(103,169,207)',
  moderate: 'rgb(209,229,240)',
  high: 'rgb(253,219,199)',
  severe: 'rgb(239,138,98)',
  no_travel: 'rgb(178,24,43)',
}
export const riskColor: ExpressionSpecification = [
  'match',
  ['get', 'risk'],
  'low',
  riskColors.low,
  'moderate',
  riskColors.moderate,
  'high',
  riskColors.high,
  'severe',
  riskColors.severe,
  'no_travel',
  riskColors.no_travel,
  'rgba(33,102,172,0)',
]
