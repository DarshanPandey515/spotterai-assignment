import type { Warning } from '../api/types'

export function Warnings({ warnings }: { warnings: Warning[] }) {
  const information = warnings.filter(
    (warning) => warning.code === 'route_shortfall',
  )
  const substantive = warnings.filter(
    (warning) => warning.code !== 'route_shortfall',
  )
  return (
    <>
      {substantive.length > 0 && (
        <div
          role="status"
          className="rounded-lg border border-amber/30 bg-amber/10 px-3 py-3 text-xs leading-relaxed text-amber"
        >
          {substantive.map((warning) => (
            <p key={warning.code}>{warning.message}</p>
          ))}
        </div>
      )}
      {information.map((warning) => (
        <p key={warning.code} className="text-xs leading-relaxed text-ink/55">
          {warning.message}
        </p>
      ))}
    </>
  )
}
