import type { ExpressionSpecification } from 'maplibre-gl'
import type { Risk } from '../api/types'

export const riskColors: Record<Risk, string> = {
  low: '#d4d4d4',
  moderate: '#a3a3a3',
  high: '#737373',
  severe: '#404040',
  no_travel: '#0a0a0a',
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
