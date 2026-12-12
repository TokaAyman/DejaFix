import { useState, type ReactNode } from 'react'

export function Card({ title, subtitle, action, children, className = '' }: {
  title?: ReactNode
  subtitle?: ReactNode
  action?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section className={`min-w-0 rounded-2xl border border-line bg-surface p-5 shadow-[0_1px_2px_rgba(0,0,0,0.04)] ${className}`}>
      {(title || action) && (
        <header className="mb-4 flex items-start justify-between gap-3">
          <div className="min-w-0">
            {title && <h2 className="text-[15px] font-semibold text-ink">{title}</h2>}
            {subtitle && <p className="mt-0.5 text-[13px] text-muted">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  )
}

export function CategoryBadge({ category }: { category: string }) {
  return (
    <span className="inline-flex items-center rounded-md border border-line bg-surface-2 px-1.5 py-0.5 font-mono text-[11px] text-muted">
      {category}
    </span>
  )
}

export function RepeatBadge({ times }: { times: number }) {
  if (times < 2) return null
  return (
    <span className="inline-flex items-center gap-1 rounded-md bg-repeat-soft px-1.5 py-0.5 text-[11px] font-semibold text-ink">
      <span className="inline-block h-2 w-2 rounded-full bg-repeat" aria-hidden />
      seen {times}×
    </span>
  )
}

const MATCH_LABEL: Record<string, string> = {
  exact: 'Exact repeat',
  near: 'Same error',
  text: 'Related',
  semantic: 'Similar meaning',
}

export function MatchBadge({ match }: { match: string }) {
  const strong = match === 'exact' || match === 'near'
  return (
    <span className={`inline-flex items-center rounded-md px-1.5 py-0.5 text-[11px] font-semibold ${
      strong ? 'bg-accent text-white' : 'border border-line text-muted'}`}>
      {MATCH_LABEL[match] ?? match}
    </span>
  )
}

/** Wrap query terms in <mark>, without using innerHTML (no XSS from stored error text). */
export function Highlight({ text, query }: { text: string; query: string }) {
  const terms = Array.from(new Set(query.toLowerCase().match(/[a-z0-9_]{3,}/g) ?? []))
  if (!terms.length) return <>{text}</>
  // Whole words only, so "git" doesn't light up inside "GitLab".
  const re = new RegExp(`\\b(${terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})\\b`, 'gi')
  return (
    <>
      {text.split(re).map((part, i) => (i % 2 === 1 ? <mark key={i}>{part}</mark> : part))}
    </>
  )
}

export function firstLine(text: string, max = 140): string {
  const line = text.split('\n').find((l) => l.trim()) ?? text
  return line.length > max ? `${line.slice(0, max - 1)}…` : line
}

const ERRORISH = /(\w*(error|exception)\b|fatal:|ERR!|denied|not allowed|rejected|failed|cannot|could not|not found|not recognized|blocked|refused|already (allocated|in use))/i

/** The most informative line of an error: last line of a traceback, else the first error-like line. */
export function headline(text: string, max = 140): string {
  const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean)
  let pick = lines[0] ?? text
  if (/^traceback/i.test(pick)) {
    pick = lines[lines.length - 1]
  } else {
    pick = lines.find((l) => ERRORISH.test(l) && l.length >= 25) ?? pick
  }
  pick = pick.replace(/^!\s*/, '')
  return pick.length > max ? `${pick.slice(0, max - 1)}…` : pick
}

export function parseDate(iso: string): Date {
  return new Date(iso.endsWith('Z') || iso.includes('+') ? iso : `${iso}Z`)
}

export function timeAgo(iso: string): string {
  const s = (Date.now() - parseDate(iso).getTime()) / 1000
  if (s < 45) return 'just now'
  const m = s / 60
  if (m < 60) return `${Math.round(m)} min ago`
  const h = m / 60
  if (h < 24) return `${Math.round(h)} h ago`
  const d = h / 24
  if (d < 30) return `${Math.round(d)} day${Math.round(d) === 1 ? '' : 's'} ago`
  const mo = d / 30.4
  return `${Math.round(mo)} month${Math.round(mo) === 1 ? '' : 's'} ago`
}

export function formatDate(iso: string, withTime = false): string {
  return parseDate(iso).toLocaleString(undefined, withTime
    ? { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }
    : { day: 'numeric', month: 'short', year: 'numeric' })
}

export function CopyButton({ text, label = 'Copy' }: { text: string; label?: string }) {
  const [done, setDone] = useState(false)
  return (
    <button
      type="button"
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text)
        } catch {
          const ta = document.createElement('textarea')
          ta.value = text
          document.body.appendChild(ta)
          ta.select()
          document.execCommand('copy')
          ta.remove()
        }
        setDone(true)
        setTimeout(() => setDone(false), 1500)
      }}
      className="rounded-md border border-line bg-surface px-2 py-1 text-[12px] font-medium text-muted transition hover:text-ink focus-visible:outline-2 focus-visible:outline-accent"
    >
      {done ? '✓ Copied' : label}
    </button>
  )
}

export function Skeleton({ lines = 3 }: { lines?: number }) {
  return (
    <div className="space-y-3" aria-busy="true" aria-label="Loading">
      {Array.from({ length: lines }).map((_, i) => (
        <div key={i} className="h-4 animate-pulse rounded bg-surface-2" style={{ width: `${90 - i * 12}%` }} />
      ))}
    </div>
  )
}

export function Empty({ title, hint }: { title: string; hint?: ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-line px-4 py-8 text-center">
      <p className="text-sm font-medium text-ink">{title}</p>
      {hint && <p className="mt-1 text-[13px] text-muted">{hint}</p>}
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="rounded-xl border border-bad/40 px-4 py-4 text-sm">
      <p className="font-medium text-bad">Could not load data</p>
      <p className="mt-1 text-muted">{message}. Is the DejaFix server running?</p>
      {onRetry && (
        <button onClick={onRetry} className="mt-2 text-[13px] font-medium text-accent hover:underline">Retry</button>
      )}
    </div>
  )
}

const DEJA = 'M14.4 80V67H33.5Q38.7 67 42.2 64.8Q45.7 62.6 47.5 58.2Q49.2 53.8 49.2 47.2Q49.2 41.9 48.1 38.1Q47 34.3 44.9 31.8Q42.7 29.4 39.4 28.2Q36 27 31.5 27H14.4V14H30.9Q43.2 14 51 17.9Q58.8 21.8 62.4 29Q66 36.3 66 46.4Q66 54.2 64.2 59.9Q62.3 65.6 59.1 69.4Q55.9 73.3 51.8 75.7Q47.6 78 43 79Q38.5 80 34 80ZM6.9 80V14H23V80ZM97.3 81.4Q90.7 81.4 85.5 79.7Q80.3 77.9 76.7 74.5Q73 71.1 71.1 66.1Q69.2 61.1 69.2 54.6Q69.2 48.3 71.1 43Q72.9 37.7 76.3 33.8Q79.8 30 84.8 27.9Q89.9 25.8 96.2 25.8Q102.6 25.8 107.5 27.8Q112.3 29.9 115.5 33.9Q118.6 37.9 120.1 43.6Q121.6 49.4 121.1 56.8L79.8 57.1V48.7L111.9 48.4L106.2 52.3Q106.9 47.3 105.6 44.1Q104.3 41 101.8 39.5Q99.3 38.1 96.4 38.1Q92.9 38.1 90.2 40Q87.6 41.9 86.1 45.5Q84.6 49.1 84.6 54.3Q84.6 62.5 88.2 66.2Q91.7 69.9 97.2 69.9Q99.9 69.9 101.7 69.2Q103.5 68.4 104.7 67.2Q105.8 66.1 106.5 64.7Q107.1 63.3 107.5 62L121.5 65Q120.7 68.7 119 71.7Q117.2 74.7 114.2 76.9Q111.3 79.1 107.2 80.2Q103 81.4 97.3 81.4ZM122.3 100.8Q121.8 100.8 121.5 100.8Q121.2 100.8 120.8 100.8L119.5 87.1Q123.4 86.6 125 85.1Q126.6 83.6 126.6 79.7V27.2H142.8V80.6Q142.8 86 141.4 89.8Q140.1 93.7 137.5 96.1Q134.9 98.5 131.1 99.7Q127.2 100.8 122.3 100.8ZM134.7 19.8Q130.1 19.8 127.7 17.9Q125.2 15.9 125.2 12.3Q125.2 8.5 127.7 6.6Q130.1 4.6 134.7 4.6Q139.4 4.6 141.9 6.6Q144.3 8.5 144.3 12.2Q144.3 15.9 141.9 17.9Q139.4 19.8 134.7 19.8ZM163.1 81.4Q158.7 81.4 155.3 79.7Q151.9 77.9 150 74.6Q148.1 71.2 148.1 66.4Q148.1 61.9 149.8 59Q151.6 56 154.9 54.2Q158.3 52.5 163 51.4Q167.7 50.2 173.7 49.3Q176.6 48.8 178.6 48.3Q180.5 47.9 181.5 46.9Q182.5 45.9 182.5 44Q182.5 41.5 180.7 39.7Q178.9 37.9 174.9 37.9Q172.1 37.9 169.8 38.9Q167.6 39.9 166 41.8Q164.4 43.7 163.6 46.4L149.4 42.2Q150.7 38 153.1 34.9Q155.4 31.8 158.7 29.7Q162 27.7 166.2 26.7Q170.5 25.8 175.3 25.8Q183.3 25.8 188.4 28.3Q193.4 30.9 195.9 36.2Q198.3 41.6 198.3 50V58.1Q198.3 61.7 198.4 65.3Q198.6 69 198.8 72.7Q199.1 76.3 199.5 80H185.3Q184.9 77.7 184.5 74.5Q184.1 71.2 183.9 67.8H182Q180.6 71.6 177.9 74.8Q175.3 77.9 171.6 79.7Q167.8 81.4 163.1 81.4ZM170.4 70Q172.2 70 174.1 69.3Q175.9 68.7 177.6 67.6Q179.3 66.4 180.7 64.7Q182.1 63 182.8 61L182.6 53.1L184.8 53.6Q182.9 54.8 180.6 55.5Q178.3 56.2 175.9 56.6Q173.6 57 171.3 57.5Q169.1 57.9 167.3 58.6Q165.6 59.3 164.6 60.5Q163.6 61.7 163.6 63.8Q163.6 66.6 165.5 68.3Q167.4 70 170.4 70Z'
const FIX = 'M206.4 80V14H222.5V80ZM214.3 56.5V43.4H253V56.5ZM214.3 27.7V14H256.6V27.7ZM261.3 80V27.2H277.4V80ZM269.4 19.8Q264.8 19.8 262.3 17.9Q259.9 15.9 259.9 12.3Q259.9 8.5 262.3 6.6Q264.8 4.6 269.4 4.6Q274.1 4.6 276.5 6.6Q279 8.5 279 12.2Q279 15.9 276.5 17.9Q274.1 19.8 269.4 19.8ZM280.3 80 297.7 53.6 280.4 27.2H298.9L307.6 46.6H309.5L318.2 27.2H336.7L319.3 53.6L336.8 80H318.4L309.5 60.4H307.6L298.9 80Z'

/** The wordmark: "DejaFix" with fading copies behind it, like a deja vu. */
export function Logo({ className = 'h-9 w-auto' }: { className?: string }) {
  return (
    <svg viewBox="0 -15 352 120" className={className} aria-hidden>
      {[4, 3, 2, 1].map((i) => (
        <g key={i} transform={`translate(${i * 3.2} ${i * -4.4})`} opacity={0.45 - i * 0.08} fill="none" strokeWidth="1.2">
          <path d={DEJA} stroke="var(--ink)" />
          <path d={FIX} stroke="var(--brand)" />
        </g>
      ))}
      <path d={DEJA} fill="var(--ink)" />
      <path d={FIX} fill="var(--brand)" />
    </svg>
  )
}
