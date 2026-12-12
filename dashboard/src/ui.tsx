import { useState, type ReactNode } from 'react'

export function Card({ title, action, children, className = '' }: {
  title?: ReactNode
  action?: ReactNode
  children: ReactNode
  className?: string
}) {
  return (
    <section className={`min-w-0 rounded-2xl border border-line bg-surface p-5 shadow-[0_1px_2px_rgba(0,0,0,0.04)] ${className}`}>
      {(title || action) && (
        <header className="mb-4 flex items-center justify-between gap-3">
          <div className="min-w-0">
            {title && <h2 className="text-[15px] font-semibold text-ink">{title}</h2>}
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

// ---- logo: a DF mark with a wrench, the name, and three fading copies behind (deja vu) ----
const MARK = [
  'M41 20H131C155 21 173 32 188.5 51H154C147 45 140 42.5 131 42.5H63V105L51 118 41 124Z',
  'M207 92C215 140 180 187 126 187H84L99 164.5H126C165 164 190 130 184 92Z',
  'M100 112C106 111 110 109 113 108.5H170L153 133H112L73 187H41L57 165C70 162 78 153 78 140Z',
  'M120 59.5H224L206 84H131C131 74 127 64 120 59.5Z',
]
const WRENCH = 'M104.5 59.5 92.5 76 98 86 110 87.5 120.5 72.5C127 86 118 103 99 103.5 95 104 92 107 70 137 71 148 64 157 55.5 157A14.5 14.5 0 0 1 41 142C41 133 48 127 57 126.5L78 100C83 94 81 89 80 85 76 70 88 58 104.5 59.5ZM48.5 141.5 52 148 59 148.5 62.5 142 59.5 135 52 135Z'
const DEJA = 'M588 335.5H637L652 349V400L637 413H588V370.5L604 356.5V400H629L636 393V355.5L630 349H602.5L588 363.5Z'
  + 'M674.5 357H705L717 368.5V390H677.5V396L682 400.5H699L704 395.5H717V402L705 413H675L663 401V368.5ZM682 368.5 677.5 373V380H702V373L698 368.5Z'
  + 'M728.1 342.7A9.2 9.2 0 1 1 746.5 342.7 9.2 9.2 0 1 1 728.1 342.7ZM730 357H745.3V424L734 435.5H714.5V423H726L730 418.5Z'
  + 'M768.5 357H797L810 368.5V413H796.5V406L789 413H768.5L757 402.5V390L767.5 379.7H795V373L791.5 368.5H776L772 372 770.5 375.5H758V368ZM774.5 390 771 395.5 774.5 401H787L795 395V390Z'
const FIX = 'M823.5 335.8H878.3V349H838.5L823.5 362.5ZM824 371 839 357.5V370H873V383H839V413.5H824Z'
  + 'M886.3 342.7A8.8 8.8 0 1 1 903.9 342.7 8.8 8.8 0 1 1 886.3 342.7ZM888 357H902.5V413.5H888Z'
  + 'M910.5 357H928L939.5 373.5 950.5 357H968L948.5 384 969 413.5H952L939.5 394.5 928 413.5H911L930.5 384Z'

export function Logo({ className = 'h-16 w-auto' }: { className?: string }) {
  return (
    <svg viewBox="434 256 540 212" className={className} aria-hidden>
      <defs>
      <linearGradient id="dfA" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stopColor="#14b983"/>
      <stop offset="1" stopColor="#0d6657"/>
      </linearGradient>
      <linearGradient id="dfB" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stopColor="#0d504e"/>
      <stop offset="1" stopColor="#0b8261"/>
      </linearGradient>
      <linearGradient id="dfC" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stopColor="#0f9f72"/>
      <stop offset="1" stopColor="#45d98b"/>
      </linearGradient>
      <linearGradient id="dfD" x1="1" y1="0" x2="0" y2="1">
      <stop offset="0" stopColor="#15b57f"/>
      <stop offset="1" stopColor="#0d6f5d"/>
      </linearGradient>
      <linearGradient id="dfE" x1="1" y1="0" x2="0" y2="1">
      <stop offset="0" stopColor="#0f8f68"/>
      <stop offset="1" stopColor="#0d504e"/>
      </linearGradient>
      <linearGradient id="dfF" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stopColor="#25c78e"/>
      <stop offset="1" stopColor="#12936a"/>
      </linearGradient>
      <linearGradient id="dfW" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stopColor="var(--ink)"/>
      <stop offset="1" stopColor="var(--ink)"/>
      </linearGradient>
      </defs>
      <mask id="dfM" maskUnits="userSpaceOnUse" x="300" y="230" width="720" height="280">
      <rect x="300" y="230" width="720" height="280" fill="#fff"/>
      <path transform="translate(296.9 197.7) scale(0.467)" d="M374 295H464C513 299 541 337 541 377C541 425 508 462 459 462H374Z" fill="#3a3a3a"/>
      </mask>
      <g mask="url(#dfM)">
      <g transform="translate(-34.8 -34.8)" opacity="0.45" stroke="var(--logo-echo)" strokeWidth="2.6" strokeLinejoin="round" fill="var(--logo-echo)">
      <g transform="translate(452.4 326.2) scale(0.467)" fillOpacity="0.16">
      <path d={MARK.join('')}/>
      <path d={WRENCH} fillRule="evenodd"/>
      </g>
      <g opacity="0.5" fillOpacity="0.05">
      <path d={DEJA} fillRule="evenodd"/>
      <path d={FIX}/>
      </g>
      </g>
      <g transform="translate(-23.2 -23.2)" opacity="0.7" stroke="var(--logo-echo)" strokeWidth="2.6" strokeLinejoin="round" fill="var(--logo-echo)">
      <g transform="translate(452.4 326.2) scale(0.467)" fillOpacity="0.16">
      <path d={MARK.join('')}/>
      <path d={WRENCH} fillRule="evenodd"/>
      </g>
      <g opacity="0.5" fillOpacity="0.05">
      <path d={DEJA} fillRule="evenodd"/>
      <path d={FIX}/>
      </g>
      </g>
      <g transform="translate(-11.6 -11.6)" opacity="0.95" stroke="var(--logo-echo)" strokeWidth="2.6" strokeLinejoin="round" fill="var(--logo-echo)">
      <g transform="translate(452.4 326.2) scale(0.467)" fillOpacity="0.16">
      <path d={MARK.join('')}/>
      <path d={WRENCH} fillRule="evenodd"/>
      </g>
      <g opacity="0.5" fillOpacity="0.05">
      <path d={DEJA} fillRule="evenodd"/>
      <path d={FIX}/>
      </g>
      </g>
      </g>
      <g>
      <g transform="translate(452.4 326.2) scale(0.467)">
      <path fill="url(#dfA)" d={MARK[0]}/>
      <path fill="url(#dfB)" d="M52 31.5H131C148 32 160 39 172 51H154C147 45 140 42.5 131 42.5H63V105L52 117.5Z"/>
      <path fill="url(#dfD)" d={MARK[1]}/>
      <path fill="url(#dfE)" d="M196 92C201 137 170 176 126 176H91.5L99 164.5H126C165 164 190 130 184 92Z"/>
      <path fill="url(#dfC)" d={MARK[3]}/>
      <path fill="url(#dfE)" d="M130 72H199L206 84H131C131 79 131 76 130 72Z"/>
      <path fill="#0c6a56" d="M224 59.5 199 72 206 84Z"/>
      <path fill="url(#dfD)" d={MARK[2]}/>
      <path fill="url(#dfE)" d="M106 121H147L153 133H112L73 187H57Z"/>
      <path fill="#0c6a56" d="M170 108.5 147 121 153 133Z"/>
      <path fill="none" stroke="#a7f3d0" strokeWidth="1.6" strokeLinejoin="round" d="M132 72H199L222.5 60M108 121H147L168.5 109.5"/>
      <path fill="url(#dfD)" fillRule="evenodd" stroke="#34c793" strokeWidth="1.4" strokeLinejoin="round" d={WRENCH}/>
      </g>
      <path d={DEJA} fillRule="evenodd" fill="url(#dfW)"/>
      <path d={FIX} fill="url(#dfF)"/>
      <path fill="#0e7c5f" d="M833 342.5H870.5L878.3 349H838.5ZM832 377H865L873 383H839ZM831.5 377 839 383V413.5L831.5 406ZM895.3 363 902.5 357V413.5L895.3 406ZM910.5 357 923 363 939.5 384H930.5ZM968 357 955 363 939.5 384H948.5ZM939.5 384 923 407 928 413.5 939.5 394.5 952 413.5 957 407Z"/>
      <path fill="none" stroke="#5eead4" strokeWidth="1.1" d="M831.5 342H871L878 336M831.5 364V406M832 376.5H865L873 370.5M895.3 358V406M912 357.5 923 363 957 407M967 357.5 955 363 923 407"/>
      </g>
    </svg>
  )
}
