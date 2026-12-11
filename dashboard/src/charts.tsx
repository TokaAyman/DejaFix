import { useState } from 'react'
import type { RepeatOffender, Stats } from './api'
import { CategoryBadge, headline, parseDate } from './ui'

function niceMax(v: number): number {
  if (v <= 4) return 4
  const step = v <= 10 ? 2 : v <= 25 ? 5 : 10
  return Math.ceil(v / step) * step
}

function Legend() {
  return (
    <div className="flex items-center gap-4 text-[12px] text-muted">
      <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-new" />New fixes</span>
      <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-repeat" />Repeats caught</span>
    </div>
  )
}

/** Stacked weekly columns: new (bottom, blue) + repeats (top, orange). One y-axis, count. */
export function WeeklyChart({ weekly }: { weekly: Stats['weekly'] }) {
  const [hover, setHover] = useState<number | null>(null)
  const max = niceMax(Math.max(1, ...weekly.map((w) => w.new + w.repeats)))
  const H = 236
  const ticks = [0, max / 2, max]
  const label = (iso: string) => parseDate(`${iso}T00:00:00Z`).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })

  return (
    <div>
      <div className="mb-3 flex justify-end"><Legend /></div>
      <div className="relative flex gap-2">
        {/* y-axis ticks */}
        <div className="relative w-6 shrink-0 text-right text-[11px] tabular-nums text-muted" style={{ height: H }}>
          {ticks.map((t) => (
            <span key={t} className="absolute right-0 -translate-y-1/2" style={{ top: H - (t / max) * H }}>{t}</span>
          ))}
        </div>
        <div className="relative flex-1">
          {/* recessive gridlines */}
          {ticks.map((t) => (
            <div key={t} className={`absolute inset-x-0 border-t ${t === 0 ? 'border-axis' : 'border-line'}`}
                 style={{ top: H - (t / max) * H }} />
          ))}
          <div className="relative flex items-end gap-[3px] sm:gap-1.5" style={{ height: H }}
               onMouseLeave={() => setHover(null)}>
            {weekly.map((w, i) => {
              const total = w.new + w.repeats
              const hNew = (w.new / max) * H
              const hRep = (w.repeats / max) * H
              const active = hover === i
              return (
                <div key={w.week_start} tabIndex={0} role="img"
                     aria-label={`Week of ${label(w.week_start)}: ${w.new} new, ${w.repeats} repeats`}
                     onMouseEnter={() => setHover(i)} onFocus={() => setHover(i)} onBlur={() => setHover(null)}
                     className="group relative flex h-full flex-1 cursor-default flex-col justify-end outline-none">
                  {/* hover target wider than the mark */}
                  <div className={`absolute inset-x-[-2px] inset-y-0 rounded-md transition ${active ? 'bg-surface-2' : ''}`} />
                  {w.repeats > 0 && (
                    <div className={`relative mx-auto w-full max-w-7 rounded-t-[4px] bg-repeat ${w.new > 0 ? 'mb-[2px]' : 'rounded-b-none'}`}
                         style={{ height: Math.max(hRep - (w.new > 0 ? 2 : 0), 2) }} />
                  )}
                  {w.new > 0 && (
                    <div className={`relative mx-auto w-full max-w-7 bg-new ${w.repeats > 0 ? '' : 'rounded-t-[4px]'}`}
                         style={{ height: Math.max(hNew, 2) }} />
                  )}
                  {active && (
                    <div className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-2 w-max -translate-x-1/2 rounded-lg border border-line bg-surface px-3 py-2 text-[12px] shadow-lg">
                      <div className="font-semibold text-ink">Week of {label(w.week_start)}</div>
                      <div className="mt-1 flex items-center gap-1.5 text-ink"><span className="h-2 w-2 rounded-sm bg-new" />{w.new} new fix{w.new === 1 ? '' : 'es'}</div>
                      <div className="flex items-center gap-1.5 text-ink"><span className="h-2 w-2 rounded-sm bg-repeat" />{w.repeats} repeat{w.repeats === 1 ? '' : 's'} caught</div>
                      {total === 0 && <div className="text-muted">No activity</div>}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
          {/* x labels: every 4th week */}
          <div className="mt-2 flex gap-[3px] text-[11px] text-muted sm:gap-1.5">
            {weekly.map((w, i) => (
              <div key={w.week_start} className="flex-1 text-center whitespace-nowrap">
                {i % 4 === 0 || i === weekly.length - 1 ? label(w.week_start) : ''}
              </div>
            ))}
          </div>
        </div>
      </div>
      <table className="sr-only">
        <caption>Weekly activity</caption>
        <thead><tr><th>Week</th><th>New fixes</th><th>Repeats caught</th></tr></thead>
        <tbody>{weekly.map((w) => <tr key={w.week_start}><td>{w.week_start}</td><td>{w.new}</td><td>{w.repeats}</td></tr>)}</tbody>
      </table>
    </div>
  )
}

/** Ranked horizontal bars (single series, orange = repeats) with direct value labels. */
export function OffendersChart({ items, onSelect }: { items: RepeatOffender[]; onSelect: (id: number) => void }) {
  const max = Math.max(1, ...items.map((o) => o.times_seen))
  return (
    <ol className="space-y-1">
      {items.map((o) => (
        <li key={o.fix_id}>
          <button type="button" onClick={() => onSelect(o.fix_id)}
                  className="group w-full rounded-lg px-2 py-2 text-left transition hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-accent">
            <div className="flex items-center justify-between gap-2">
              <span className="min-w-0 truncate font-mono text-[12.5px] text-ink" title={o.error_message}>
                {headline(o.error_message, 80)}
              </span>
              <CategoryBadge category={o.category} />
            </div>
            <div className="mt-1.5 flex items-center gap-2">
              <div className="h-2.5 flex-1">
                <div className="h-full rounded-r-[4px] bg-repeat transition-[width] duration-500"
                     style={{ width: `${(o.times_seen / max) * 100}%` }} />
              </div>
              <span className="w-8 text-right text-[13px] font-semibold tabular-nums text-ink">{o.times_seen}×</span>
            </div>
            <div className="mt-1 truncate text-[12px] text-muted">{o.projects.join(' → ')}</div>
          </button>
        </li>
      ))}
    </ol>
  )
}

/** Fixes per category: single-series bars, sorted by count. */
export function CategoryChart({ items, onSelect, selected }: {
  items: Stats['top_categories']
  onSelect: (category: string) => void
  selected: string
}) {
  const max = Math.max(1, ...items.map((c) => c.count))
  return (
    <ul className="space-y-1">
      {items.map((c) => (
        <li key={c.category}>
          <button type="button" onClick={() => onSelect(selected === c.category ? '' : c.category)}
                  aria-pressed={selected === c.category}
                  className={`flex w-full items-center gap-3 rounded-lg px-2 py-1.5 text-left transition hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-accent ${
                    selected === c.category ? 'bg-accent-soft' : ''}`}>
            <span className="w-20 shrink-0 font-mono text-[12px] text-muted">{c.category}</span>
            <div className="h-2.5 flex-1">
              <div className="h-full rounded-r-[4px] bg-new" style={{ width: `${(c.count / max) * 100}%` }} />
            </div>
            <span className="w-6 text-right text-[13px] font-semibold tabular-nums text-ink">{c.count}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}
