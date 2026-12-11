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

export function Logo({ className = 'h-7 w-7' }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <rect width="32" height="32" rx="8" fill="var(--accent)" />
      <path d="M22.5 11.5A8 8 0 1 0 24 16" fill="none" stroke="#fff" strokeWidth="2.6" strokeLinecap="round" />
      <path d="M24.6 7.6 22.9 11.9l-4.4-1.2" fill="none" stroke="#fff" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
      <path d="m12.2 16.3 2.6 2.6 5-5.2" fill="none" stroke="#fff" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}
