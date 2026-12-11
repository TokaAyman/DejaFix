import { useEffect, useState } from 'react'
import { api } from './api'
import { useAsync } from './hooks'
import { Card, CopyButton, ErrorState, Skeleton } from './ui'

const PERIODS = [7, 30] as const

export function DigestCard({ refreshKey, onSelect }: { refreshKey: number; onSelect: (id: number) => void }) {
  const [days, setDays] = useState<number>(7)
  const digest = useAsync(() => api.digest(days), [days])
  useEffect(() => {
    if (refreshKey) digest.reload()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshKey])

  const d = digest.data
  const saved = d ? (d.time_saved_minutes >= 60 ? `${(d.time_saved_minutes / 60).toFixed(1)} h` : `${d.time_saved_minutes} min`) : ''

  return (
    <Card
      title="Digest"
      subtitle="What broke and what kept coming back"
      action={
        <div className="flex rounded-lg border border-line p-0.5" role="group" aria-label="Digest period">
          {PERIODS.map((p) => (
            <button key={p} type="button" onClick={() => setDays(p)} aria-pressed={days === p}
                    className={`rounded-md px-2 py-0.5 text-[12px] font-medium ${days === p ? 'bg-accent text-white' : 'text-muted hover:text-ink'}`}>
              {p}d
            </button>
          ))}
        </div>
      }
    >
      {digest.error ? <ErrorState message={digest.error} onRetry={digest.reload} />
        : !d ? <Skeleton lines={4} />
        : (
          <div className="space-y-3">
            <dl className="grid grid-cols-3 gap-2 text-center">
              <div className="rounded-lg bg-surface-2 px-2 py-2">
                <dt className="text-[11px] text-muted">Errors</dt>
                <dd className="text-lg font-semibold tabular-nums">{d.errors_logged}</dd>
              </div>
              <div className="rounded-lg bg-surface-2 px-2 py-2">
                <dt className="text-[11px] text-muted">Repeats</dt>
                <dd className="text-lg font-semibold tabular-nums">{d.repeats_caught}</dd>
              </div>
              <div className="rounded-lg bg-surface-2 px-2 py-2">
                <dt className="text-[11px] text-muted">Saved</dt>
                <dd className="text-lg font-semibold tabular-nums">≈ {saved}</dd>
              </div>
            </dl>
            {d.top_repeats.length > 0 && (
              <div>
                <h3 className="mb-1 text-[12px] font-semibold uppercase tracking-wide text-muted">Kept coming back</h3>
                <ul className="space-y-0.5">
                  {d.top_repeats.slice(0, 3).map((i) => (
                    <li key={i.fix_id}>
                      <button type="button" onClick={() => onSelect(i.fix_id)}
                              className="flex w-full items-center gap-2 rounded-md px-1.5 py-1 text-left hover:bg-surface-2">
                        <span className="h-2 w-2 shrink-0 rounded-full bg-repeat" aria-hidden />
                        <span className="min-w-0 flex-1 truncate font-mono text-[12px] text-ink">{i.error_headline}</span>
                        <span className="text-[12px] font-semibold tabular-nums text-ink">{i.times_total}×</span>
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {d.suggestions.length > 0 && (
              <ul className="space-y-1.5 border-t border-line pt-3">
                {d.suggestions.slice(0, 2).map((s) => (
                  <li key={s} className="flex gap-2 text-[12.5px] leading-snug text-ink">
                    <span aria-hidden className="text-accent">→</span><span>{s}</span>
                  </li>
                ))}
              </ul>
            )}
            <div className="flex items-center justify-between border-t border-line pt-3">
              <span className="text-[12px] text-muted">For a standup, retro or team chat</span>
              <CopyButton text={d.markdown} label="Copy as Markdown" />
            </div>
          </div>
        )}
    </Card>
  )
}
