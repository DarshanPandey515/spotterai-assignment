import type { Risk } from '../api/types'

export const riskLabels: Record<Risk, string> = {
  low: 'Low',
  moderate: 'Moderate',
  high: 'High',
  severe: 'Severe',
  no_travel: 'No Travel',
}
export const number = (value: number | null, digits = 1) =>
  value === null
    ? 'Unavailable'
    : value.toLocaleString('en-US', {
        maximumFractionDigits: digits,
        minimumFractionDigits: digits,
      })
export const duration = (hours: number) => {
  const total = Math.round(hours * 60)
  return `${Math.floor(total / 60)}h ${total % 60}m`
}
