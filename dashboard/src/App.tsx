import { useCallback, useEffect, useRef, useState } from 'react'
import { api, type TimelineEvent } from './api'
import { CategoryChart, OffendersChart, WeeklyChart } from './charts'
import { DigestCard } from './digest'
import { useAsync, useLiveEvents, useTheme } from './hooks'
import { Explorer, FixDrawer, LiveDot, LiveFeed, StatTiles } from './panels'
import { Card, CopyButton, Empty, ErrorState, Logo, Skeleton, headline } from './ui'

const REPO = 'https://github.com/TokaAyman/DejaFix'

function Toast({ event, onClose, onOpen }: { event: TimelineEvent; onClose: () => void; onOpen: () => void }) {
  useEffect(() => {
    const t = setTimeout(onClose, 6000)
    return () => clearTimeout(t)
  }, [event, onClose])
  const repeat = event.kind === 'repeat'
  return (
    <div role="status" className="fixed right-4 bottom-4 left-4 z-30 sm:left-auto sm:w-[380px]">
      <button type="button" onClick={onOpen}
              className="toast-in w-full rounded-2xl border border-line bg-surface p-4 text-left shadow-xl">
        <div className="flex items-center gap-2 text-[13px] font-semibold text-ink">
          <span className={`h-2.5 w-2.5 rounded-full ${repeat ? 'bg-repeat' : 'bg-new'}`} aria-hidden />
          {repeat ? `Déjà vu! Repeat caught in ${event.project}` : `New fix saved in ${event.project}`}
        </div>
        <p className="mt-1 truncate font-mono text-[12px] text-muted">{headline(event.error_message, 70)}</p>
        {repeat && event.origin_project !== event.project && (
          <p className="mt-1 text-[12px] text-muted">Reused the fix from {event.origin_project}</p>
        )}
      </button>
    </div>
  )
}

function ConnectCard() {
  const url = `${window.location.origin}/mcp`
  const cmd = `claude mcp add --transport http dejafix ${url}`
  return (
    <Card title="Connect your AI assistant" subtitle="Any MCP client: Claude Code, Claude Desktop, Cursor, Antigravity.">
      <div className="space-y-2">
        <div className="flex items-center gap-2 rounded-lg bg-surface-2 px-3 py-2">
          <code className="min-w-0 flex-1 truncate font-mono text-[12px] text-ink">{url}</code>
          <CopyButton text={url} />
        </div>
        <div className="flex items-center gap-2 rounded-lg bg-surface-2 px-3 py-2">
          <code className="min-w-0 flex-1 truncate font-mono text-[12px] text-ink">{cmd}</code>
          <CopyButton text={cmd} />
        </div>
        <p className="text-[12px] text-muted">
          <b className="font-medium text-ink">On claude.ai:</b> add the first address as a custom connector. Then, in your chat,
          open + → Connectors, switch DejaFix on, and set Tool access to “Always available”. Without this, claude.ai may
          answer without checking your past fixes.{' '}
          <a href={`${REPO}#connect-your-ai`} className="font-medium text-accent hover:underline" target="_blank" rel="noreferrer">Setup guide</a>
        </p>
      </div>
    </Card>
  )
}

export default function App() {
  const [theme, toggleTheme] = useTheme()
  const stats = useAsync(() => api.stats(), [])
  const projects = useAsync(() => api.projects(), [])
  const offenders = useAsync(() => api.offenders(), [])
  const initialFeed = useAsync(() => api.timeline(), [])

  const [feed, setFeed] = useState<TimelineEvent[]>([])
  const [fresh, setFresh] = useState<Set<number>>(new Set())
  const [toast, setToast] = useState<TimelineEvent | null>(null)
  const [refreshKey, setRefreshKey] = useState(0)
  const [selected, setSelected] = useState<number | null>(null)
  const [category, setCategory] = useState('')
  const seeded = useRef(false)

  useEffect(() => {
    if (initialFeed.data && !seeded.current) {
      seeded.current = true
      setFeed(initialFeed.data.slice(0, 12))
    }
  }, [initialFeed.data])

  const refreshAll = useCallback(() => {
    stats.reload()
    projects.reload()
    offenders.reload()
    setRefreshKey((k) => k + 1)
  }, [stats, projects, offenders])

  const status = useLiveEvents((ev) => {
    setFeed((f) => [ev, ...f.filter((x) => x.occurrence_id !== ev.occurrence_id)].slice(0, 30))
    setFresh((s) => new Set(s).add(ev.occurrence_id))
    setToast(ev)
    refreshAll()
  })

  const closeToast = useCallback(() => setToast(null), [])
  const closeDrawer = useCallback(() => setSelected(null), [])

  return (
    <div className="min-h-screen bg-page font-sans text-ink">
      <header className="sticky top-0 z-20 border-b border-line bg-page/85 backdrop-blur">
        <div className="mx-auto flex max-w-[1240px] items-center gap-3 px-4 py-3 sm:px-6">
          <Logo />
          <div className="min-w-0">
            <h1 className="text-[17px] leading-tight font-semibold">DejaFix</h1>
            <p className="hidden truncate text-[12px] text-muted sm:block">
              Your AI assistant’s memory of every error you’ve already fixed
            </p>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <LiveDot status={status} />
            <a href="/docs" className="hidden rounded-lg px-2.5 py-1.5 text-[13px] text-muted hover:text-ink sm:inline">API</a>
            <a href={REPO} target="_blank" rel="noreferrer" className="hidden rounded-lg px-2.5 py-1.5 text-[13px] text-muted hover:text-ink sm:inline">GitHub</a>
            <button type="button" onClick={toggleTheme} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
                    className="rounded-lg border border-line px-2.5 py-1.5 text-[13px] text-muted hover:text-ink">
              {theme === 'dark' ? '☀' : '☾'}
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1240px] space-y-4 px-4 py-5 sm:px-6 lg:space-y-5 lg:py-7">
        {stats.error ? <ErrorState message={stats.error} onRetry={stats.reload} />
          : stats.data ? <StatTiles stats={stats.data} />
          : <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <div key={i} className="h-[108px] animate-pulse rounded-2xl bg-surface" />)}</div>}

        <div className="grid gap-4 lg:grid-cols-3 lg:gap-5">
          <Card className="lg:col-span-2" title="Activity" subtitle="Errors logged per week, last 16 weeks">
            {stats.data ? <WeeklyChart weekly={stats.data.weekly} /> : <Skeleton lines={6} />}
          </Card>
          <Card title="Live feed" subtitle="Saved by AI assistants in real time" action={<LiveDot status={status} />}>
            {initialFeed.error ? <ErrorState message={initialFeed.error} onRetry={initialFeed.reload} />
              : initialFeed.loading ? <Skeleton lines={6} />
              : <LiveFeed events={feed} freshIds={fresh} onSelect={setSelected} />}
          </Card>
        </div>

        <div className="grid gap-4 lg:grid-cols-3 lg:gap-5">
          <Card className="lg:col-span-2" title="Explore fixes" subtitle="Search every fix you have ever saved, or browse a project timeline">
            <Explorer projects={projects.data ?? []} category={category} setCategory={setCategory}
                      onSelect={setSelected} refreshKey={refreshKey} />
          </Card>
          <div className="min-w-0 space-y-4 lg:space-y-5">
            <Card title="Repeat offenders" subtitle="Errors that keep coming back">
              {offenders.error ? <ErrorState message={offenders.error} onRetry={offenders.reload} />
                : !offenders.data ? <Skeleton lines={6} />
                : offenders.data.length ? <OffendersChart items={offenders.data} onSelect={setSelected} />
                : <Empty title="No repeats yet" hint="When an error comes back, it shows up here." />}
            </Card>
            <DigestCard refreshKey={refreshKey} onSelect={setSelected} />
            <Card title="By category" subtitle="Click to filter">
              {stats.data ? (stats.data.top_categories.length
                ? <CategoryChart items={stats.data.top_categories} selected={category} onSelect={setCategory} />
                : <Empty title="No fixes yet" />) : <Skeleton lines={5} />}
            </Card>
            <ConnectCard />
          </div>
        </div>

        <footer className="pt-2 pb-6 text-center text-[12px] text-muted">
          DejaFix · local-first, secrets redacted before saving · demo data is fictional
        </footer>
      </main>

      {toast && <Toast event={toast} onClose={closeToast} onOpen={() => { setSelected(toast.fix_id); setToast(null) }} />}
      <FixDrawer id={selected} onClose={closeDrawer} />
    </div>
  )
}
