import type { ExpressionSpecification } from 'maplibre-gl'
import type { Risk } from '../api/types'

export const riskColors: Record<Risk, string> = {
  low: '#16a34a',
  moderate: '#eab308',
  high: '#f97316',
  severe: '#dc2626',
  no_travel: '#881337',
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
  '#fafafa',
]
