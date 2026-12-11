import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, CATEGORIES, type FixDetail, type ProjectSummary, type SearchHit, type Stats, type TimelineEvent } from './api'
import { useAsync, useDebounced, type LiveStatus } from './hooks'
import {
  CategoryBadge, CopyButton, Empty, ErrorState, Highlight, MatchBadge, RepeatBadge, Skeleton,
  formatDate, headline, parseDate, timeAgo,
} from './ui'

// ---------------------------------------------------------------- stat tiles

function Tile({ label, value, note, accent }: { label: string; value: string; note?: string; accent?: 'repeat' }) {
  return (
    <div className="rounded-2xl border border-line bg-surface p-4 sm:p-5">
      <div className="flex items-center gap-2 text-[13px] text-muted">
        {accent === 'repeat' && <span className="h-2 w-2 rounded-full bg-repeat" aria-hidden />}
        {label}
      </div>
      <div className="mt-1 text-3xl font-semibold tracking-tight text-ink sm:text-[34px]">{value}</div>
      {note && <div className="mt-1 text-[12px] text-muted">{note}</div>}
    </div>
  )
}

export function StatTiles({ stats }: { stats: Stats }) {
  const hours = stats.time_saved_minutes / 60
  const saved = hours >= 1 ? `${hours.toFixed(hours >= 10 ? 0 : 1)} h` : `${stats.time_saved_minutes} min`
  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4 lg:gap-4">
      <Tile label="Fixes remembered" value={String(stats.total_fixes)} note={`+${stats.fixes_this_week} this week`} />
      <Tile label="Projects" value={String(stats.total_projects)} note={`${stats.total_occurrences} errors logged`} />
      <Tile label="Repeats caught" value={String(stats.repeats_caught)} accent="repeat"
            note={`${stats.repeats_this_week} this week`} />
      <Tile label="Time saved" value={`≈ ${saved}`}
            note={stats.measured_repeats > 0
              ? `measured on ${stats.measured_repeats} of ${stats.repeats_caught} repeats, ${stats.minutes_per_repeat} min assumed for the rest`
              : `assumes ${stats.minutes_per_repeat} min per repeat`} />
    </div>
  )
}

// ----------------------------------------------------------------- live feed

const STATUS_TEXT: Record<LiveStatus, string> = {
  connecting: 'Connecting…', live: 'Live', polling: 'Live (polling)', offline: 'Offline',
}

export function LiveDot({ status }: { status: LiveStatus }) {
  const ok = status === 'live' || status === 'polling'
  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-line px-2.5 py-1 text-[12px] font-medium text-ink">
      <span className={`h-2 w-2 rounded-full ${ok ? 'pulse-dot bg-good' : status === 'offline' ? 'bg-bad' : 'bg-axis'}`} />
      {STATUS_TEXT[status]}
    </span>
  )
}

function KindLabel({ kind }: { kind: 'new' | 'repeat' }) {
  return kind === 'repeat' ? (
    <span className="inline-flex items-center gap-1.5 text-[12px] font-semibold text-ink">
      <span className="h-2 w-2 rounded-full bg-repeat" aria-hidden />Repeat caught
    </span>
  ) : (
    <span className="inline-flex items-center gap-1.5 text-[12px] font-semibold text-ink">
      <span className="h-2 w-2 rounded-full bg-new" aria-hidden />New fix
    </span>
  )
}

export function LiveFeed({ events, freshIds, onSelect }: {
  events: TimelineEvent[]
  freshIds: Set<number>
  onSelect: (id: number) => void
}) {
  // Re-render every 30s so "x min ago" stays honest.
  const [, setNow] = useState(0)
  useEffect(() => {
    const t = setInterval(() => setNow((n) => n + 1), 30000)
    return () => clearInterval(t)
  }, [])

  if (!events.length) return <Empty title="Waiting for the first fix" hint="Saved fixes appear here instantly." />
  return (
    <ul className="-mx-2 max-h-[340px] space-y-0.5 overflow-y-auto">
      {events.map((e) => (
        <li key={e.occurrence_id}>
          <button type="button" onClick={() => onSelect(e.fix_id)}
                  className={`w-full rounded-lg px-2 py-2 text-left transition hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-accent ${
                    freshIds.has(e.occurrence_id) ? 'flash-in' : ''}`}>
            <div className="flex items-center justify-between gap-2">
              <KindLabel kind={e.kind} />
              <span className="text-[12px] text-muted" title={formatDate(e.seen_at, true)}>{timeAgo(e.seen_at)}</span>
            </div>
            <div className="mt-0.5 truncate font-mono text-[12.5px] text-ink">{headline(e.error_message, 90)}</div>
            <div className="mt-0.5 truncate text-[12px] text-muted">
              {e.project}
              {e.saved_by && <> · by {e.saved_by}</>}
              {e.kind === 'repeat' && e.origin_project !== e.project && <> · first fixed in {e.origin_project}</>}
            </div>
          </button>
        </li>
      ))}
    </ul>
  )
}

// ------------------------------------------------------------------ explorer

function groupByDay(events: TimelineEvent[]): [string, TimelineEvent[]][] {
  const groups = new Map<string, TimelineEvent[]>()
  for (const e of events) {
    const key = parseDate(e.seen_at).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })
    const list = groups.get(key) ?? []
    list.push(e)
    groups.set(key, list)
  }
  return [...groups.entries()]
}

function TimelineView({ events, showProject, onSelect }: {
  events: TimelineEvent[]
  showProject: boolean
  onSelect: (id: number) => void
}) {
  const PAGE = 12
  const [shown, setShown] = useState(PAGE)
  if (!events.length) return <Empty title="No history here yet" hint="Fixes saved by your AI assistant will show up on this timeline." />
  const more = events.length - shown
  return (
    <div className="space-y-6">
      {groupByDay(events.slice(0, shown)).map(([day, list]) => (
        <section key={day}>
          <h3 className="mb-2 text-[12px] font-semibold uppercase tracking-wide text-muted">{day}</h3>
          <ol className="relative ml-1.5 border-l border-line">
            {list.map((e) => (
              <li key={e.occurrence_id} className="relative pl-5">
                <span className={`absolute top-3.5 -left-[5px] h-2.5 w-2.5 rounded-full ring-2 ring-surface ${
                  e.kind === 'repeat' ? 'bg-repeat' : 'bg-new'}`} aria-hidden />
                <button type="button" onClick={() => onSelect(e.fix_id)}
                        className="w-full rounded-lg px-2 py-2 text-left transition hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-accent">
                  <div className="flex flex-wrap items-center gap-2">
                    <KindLabel kind={e.kind} />
                    <CategoryBadge category={e.category} />
                    {showProject && <span className="text-[12px] font-medium text-ink">{e.project}</span>}
                    <span className="ml-auto text-[12px] text-muted">
                      {parseDate(e.seen_at).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })}
                    </span>
                  </div>
                  <p className="mt-1 font-mono text-[12.5px] leading-relaxed wrap-anywhere text-ink">{headline(e.error_message, 160)}</p>
                  <p className="mt-1 line-clamp-2 text-[13px] text-muted"><span className="font-medium text-ink">Fix:</span> {e.fix}</p>
                  {e.kind === 'repeat' && e.origin_project !== e.project && (
                    <p className="mt-1 text-[12px] text-muted">↺ Already solved in <span className="font-medium text-ink">{e.origin_project}</span></p>
                  )}
                </button>
              </li>
            ))}
          </ol>
        </section>
      ))}
      {more > 0 && (
        <button type="button" onClick={() => setShown((s) => s + PAGE * 2)}
                className="w-full rounded-xl border border-line py-2 text-[13px] font-medium text-muted transition hover:text-ink">
          Show older entries ({more} more)
        </button>
      )}
    </div>
  )
}

function SearchResults({ hits, query, onSelect }: { hits: SearchHit[]; query: string; onSelect: (id: number) => void }) {
  if (!hits.length) {
    return <Empty title={`No past fixes for “${query}”`} hint="Nothing remembered yet. Once it is fixed, your assistant saves it here." />
  }
  return (
    <ol className="space-y-2">
      {hits.map((h, i) => (
        <li key={h.fix.id}>
          <button type="button" onClick={() => onSelect(h.fix.id)}
                  className={`w-full rounded-xl border p-3 text-left transition hover:border-accent focus-visible:outline-2 focus-visible:outline-accent ${
                    i === 0 && (h.match === 'exact' || h.match === 'near') ? 'border-accent bg-accent-soft' : 'border-line'}`}>
            <div className="flex flex-wrap items-center gap-2">
              <MatchBadge match={h.match} />
              <CategoryBadge category={h.fix.category} />
              <RepeatBadge times={h.fix.times_seen} />
              {h.fix.worked === true && <span className="text-[12px] font-medium text-good">✓ worked before</span>}
              {h.fix.worked === false && <span className="text-[12px] font-medium text-bad">✗ failed last time</span>}
              <span className="ml-auto text-[12px] text-muted">{timeAgo(h.fix.last_seen_at)}</span>
            </div>
            <p className="mt-2 font-mono text-[12.5px] leading-relaxed wrap-anywhere text-ink">
              <Highlight text={headline(h.fix.error_message, 200)} query={query} />
            </p>
            <p className="mt-1.5 text-[13px] text-ink"><span className="font-semibold">Fix:</span> <Highlight text={h.fix.fix} query={query} /></p>
            <p className="mt-1.5 text-[12px] text-muted">{h.projects.join(' → ')}</p>
          </button>
        </li>
      ))}
    </ol>
  )
}

export function Explorer({ projects, category, setCategory, onSelect, refreshKey }: {
  projects: ProjectSummary[]
  category: string
  setCategory: (c: string) => void
  onSelect: (id: number) => void
  refreshKey: number
}) {
  const [query, setQuery] = useState('')
  const [project, setProject] = useState('')
  const q = useDebounced(query.trim(), 200)

  const timeline = useAsync(() => api.timeline(project || undefined), [project])
  const search = useAsync(
    () => (q ? api.search(q, project || undefined, category || undefined) : Promise.resolve([] as SearchHit[])),
    [q, project, category],
  )
  // Live updates refresh silently.
  useEffect(() => {
    if (refreshKey) { timeline.reload(); search.reload() }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshKey])

  const events = useMemo(
    () => (timeline.data ?? []).filter((e) => !category || e.category === category),
    [timeline.data, category],
  )
  const active = q ? search : timeline

  return (
    <div>
      <div className="flex flex-col gap-2 sm:flex-row">
        <label className="relative flex-1">
          <span className="sr-only">Search past errors</span>
          <svg viewBox="0 0 20 20" className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted" aria-hidden>
            <path fill="currentColor" d="M8.5 3a5.5 5.5 0 0 1 4.38 8.83l3.65 3.64-1.06 1.06-3.64-3.65A5.5 5.5 0 1 1 8.5 3Zm0 1.5a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z" />
          </svg>
          <input value={query} onChange={(e) => setQuery(e.target.value)} type="search"
                 placeholder='Paste an error, e.g. "Permission denied (publickey)"'
                 className="w-full rounded-xl border border-line bg-surface py-2.5 pr-3 pl-9 text-sm text-ink placeholder:text-muted focus:border-accent focus:outline-none" />
        </label>
        <select value={project} onChange={(e) => setProject(e.target.value)} aria-label="Filter by project"
                className="rounded-xl border border-line bg-surface px-3 py-2.5 text-sm text-ink focus:border-accent focus:outline-none">
          <option value="">All projects</option>
          {projects.map((p) => <option key={p.project} value={p.project}>{p.project} ({p.fix_count})</option>)}
        </select>
      </div>
      <div className="mt-3 flex flex-wrap gap-1.5" role="group" aria-label="Filter by category">
        {['', ...CATEGORIES].map((c) => (
          <button key={c || 'all'} type="button" onClick={() => setCategory(c)} aria-pressed={category === c}
                  className={`rounded-full border px-2.5 py-1 text-[12px] font-medium transition ${
                    category === c ? 'border-accent bg-accent text-white' : 'border-line text-muted hover:text-ink'}`}>
            {c || 'all'}
          </button>
        ))}
      </div>
      <div className="mt-2 mb-4 text-[12px] text-muted">
        {q ? 'Ranked: exact repeats first, then related fixes (BM25 full-text + feedback).'
           : `Timeline${project ? ` for ${project}` : ' across all projects'}, newest first.`}
      </div>
      {active.error ? <ErrorState message={active.error} onRetry={active.reload} />
        : active.loading && !active.data ? <Skeleton lines={5} />
        : q ? <SearchResults hits={search.data ?? []} query={q} onSelect={onSelect} />
        : <TimelineView key={`${project}|${category}`} events={events} showProject={!project} onSelect={onSelect} />}
    </div>
  )
}

// ---------------------------------------------------------------- fix drawer

function Section({ title, children, action }: { title: string; children: ReactNode; action?: ReactNode }) {
  return (
    <section className="mt-5">
      <div className="mb-1.5 flex items-center justify-between">
        <h3 className="text-[12px] font-semibold uppercase tracking-wide text-muted">{title}</h3>
        {action}
      </div>
      {children}
    </section>
  )
}

export function FixDrawer({ id, onClose }: { id: number | null; onClose: () => void }) {
  const detail = useAsync<FixDetail | null>(() => (id ? api.fix(id) : Promise.resolve(null)), [id])
  useEffect(() => {
    if (!id) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [id, onClose])

  if (!id) return null
  const f = detail.data

  return (
    <div className="fixed inset-0 z-40" role="dialog" aria-modal="true" aria-label="Fix detail">
      <div className="absolute inset-0 bg-black/40 backdrop-blur-[1px]" onClick={onClose} />
      <aside className="absolute inset-y-0 right-0 flex w-full max-w-[560px] flex-col border-l border-line bg-surface shadow-2xl">
        <header className="flex items-center justify-between border-b border-line px-5 py-4">
          <div className="min-w-0">
            <div className="text-[12px] text-muted">Fix #{id}</div>
            <div className="truncate text-[15px] font-semibold text-ink">{f ? f.project : 'Loading…'}</div>
          </div>
          <button type="button" onClick={onClose} autoFocus aria-label="Close"
                  className="rounded-lg p-2 text-muted hover:bg-surface-2 hover:text-ink">✕</button>
        </header>
        <div className="flex-1 overflow-y-auto px-5 pb-8">
          {detail.error ? <div className="mt-5"><ErrorState message={detail.error} onRetry={detail.reload} /></div>
            : !f ? <div className="mt-5"><Skeleton lines={6} /></div>
            : (
              <>
                <div className="mt-4 flex flex-wrap items-center gap-2">
                  <CategoryBadge category={f.category} />
                  <RepeatBadge times={f.times_seen} />
                  {f.tags.map((t) => <span key={t} className="rounded-md bg-surface-2 px-1.5 py-0.5 text-[11px] text-muted">#{t}</span>)}
                </div>
                <Section title="Error" action={<CopyButton text={f.error_message} />}>
                  <pre className="max-h-56 overflow-auto rounded-xl bg-surface-2 p-3 font-mono text-[12px] leading-relaxed whitespace-pre-wrap wrap-anywhere text-ink">{f.error_message}</pre>
                </Section>
                {f.cause && (
                  <Section title="Root cause"><p className="text-sm leading-relaxed text-ink">{f.cause}</p></Section>
                )}
                <Section title="Fix" action={<CopyButton text={f.fix} />}>
                  <p className="text-sm leading-relaxed text-ink">{f.fix}</p>
                </Section>
                {f.commands && (
                  <Section title="Commands" action={<CopyButton text={f.commands} label="Copy commands" />}>
                    <pre className="overflow-x-auto rounded-xl bg-[#15171c] p-3 font-mono text-[12px] leading-relaxed text-[#e6e6e6]">
                      {f.commands.split('\n').map((l, i) => (
                        <div key={i}>{l.trim().startsWith('#') ? <span className="text-[#8b949e]">{l}</span> : <><span className="text-[#7d8590] select-none">$ </span>{l}</>}</div>
                      ))}
                    </pre>
                  </Section>
                )}
                <Section title="When reused">
                  {f.worked_count + f.failed_count === 0 ? (
                    <p className="text-[13px] text-muted">
                      No reuse reports yet. After your AI assistant reuses this fix, it reports whether it worked.
                    </p>
                  ) : (
                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px]">
                      <span className="font-medium text-good">✓ Worked {f.worked_count}×</span>
                      <span className={`font-medium ${f.failed_count ? 'text-bad' : 'text-muted'}`}>✗ Failed {f.failed_count}×</span>
                    </div>
                  )}
                  <p className="mt-1.5 text-[12px] text-muted">
                    Reported automatically by the AI via <code className="font-mono">mark_fix_result</code>. Failed fixes rank lower in search.
                  </p>
                </Section>
                <Section title={`Seen ${f.times_seen} time${f.times_seen === 1 ? '' : 's'}`}>
                  {(() => {
                    const reuse = f.occurrences.slice(1).map((o) => o.minutes_to_fix).filter((m): m is number => m != null)
                    if (f.original_minutes == null || reuse.length === 0) return null
                    const avg = reuse.reduce((a, b) => a + b, 0) / reuse.length
                    return (
                      <p className="mb-2 rounded-lg bg-surface-2 px-3 py-2 text-[13px] text-ink">
                        First fix took <b>{f.original_minutes} min</b>; with DejaFix it took <b>{avg.toFixed(0)} min</b> on
                        average ({reuse.length}× reused, measured).
                      </p>
                    )
                  })()}
                  <ol className="relative ml-1.5 border-l border-line">
                    {f.occurrences.map((o, i) => (
                      <li key={o.id} className="relative py-1.5 pl-4 text-[13px]">
                        <span className={`absolute top-3 -left-[4.5px] h-2 w-2 rounded-full ${i === 0 ? 'bg-new' : 'bg-repeat'}`} aria-hidden />
                        <span className="font-medium text-ink">{o.project}</span>
                        <span className="text-muted"> · {formatDate(o.seen_at, true)}{o.saved_by ? ` · by ${o.saved_by}` : ''}{o.tool_context ? ` · via ${o.tool_context}` : ''}</span>
                        {o.minutes_to_fix != null && (
                          <span className={`ml-1 text-[12px] font-medium ${i === 0 ? 'text-muted' : 'text-good'}`}>
                            · fixed in {o.minutes_to_fix} min
                          </span>
                        )}
                        {i === 0 && <span className="ml-1 text-[12px] text-muted">(first fix)</span>}
                      </li>
                    ))}
                  </ol>
                </Section>
                <p className="mt-6 font-mono text-[11px] text-muted">fingerprint {f.error_fingerprint}</p>
              </>
            )}
        </div>
      </aside>
    </div>
  )
}
