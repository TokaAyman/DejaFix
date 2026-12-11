import { useCallback, useEffect, useRef, useState } from 'react'
import { api, type TimelineEvent } from './api'

export interface Async<T> {
  data: T | undefined
  error: string | undefined
  loading: boolean
  reload: () => void
}

/** Fetch on mount / when deps change; `reload()` refetches without flashing the loading state. */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]): Async<T> {
  const [data, setData] = useState<T>()
  const [error, setError] = useState<string>()
  const [loading, setLoading] = useState(true)
  const [tick, setTick] = useState(0)
  const fnRef = useRef(fn)
  fnRef.current = fn
  const silent = useRef(false)

  useEffect(() => {
    let alive = true
    if (!silent.current) setLoading(true) // new query/filter: show loading; reload(): stay quiet
    silent.current = false
    fnRef.current()
      .then((d) => { if (alive) { setData(d); setError(undefined) } })
      .catch((e: unknown) => { if (alive) setError(e instanceof Error ? e.message : String(e)) })
      .finally(() => { if (alive) setLoading(false) })
    return () => { alive = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick])

  const reload = useCallback(() => { silent.current = true; setTick((t) => t + 1) }, [])
  return { data, error, loading, reload }
}

export function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms)
    return () => clearTimeout(t)
  }, [value, ms])
  return v
}

export type Theme = 'light' | 'dark'

export function useTheme(): [Theme, () => void] {
  const [theme, setTheme] = useState<Theme>(() => {
    try {
      const saved = localStorage.getItem('dejafix-theme')
      if (saved === 'light' || saved === 'dark') return saved
    } catch { /* storage blocked */ }
    return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  })
  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    try { localStorage.setItem('dejafix-theme', theme) } catch { /* ignore */ }
  }, [theme])
  return [theme, () => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))]
}

export type LiveStatus = 'connecting' | 'live' | 'polling' | 'offline'

/** Server-Sent Events with an automatic 3-second polling fallback. */
export function useLiveEvents(onEvent: (e: TimelineEvent) => void): LiveStatus {
  const [status, setStatus] = useState<LiveStatus>('connecting')
  const cb = useRef(onEvent)
  cb.current = onEvent

  useEffect(() => {
    let last = -1
    let es: EventSource | null = null
    let pollTimer: ReturnType<typeof setInterval> | null = null
    let failures = 0
    let closed = false

    const deliver = (ev: TimelineEvent) => {
      if (ev.occurrence_id <= last) return
      last = ev.occurrence_id
      cb.current(ev)
    }

    const startPolling = () => {
      if (pollTimer || closed) return
      setStatus('polling')
      pollTimer = setInterval(async () => {
        try {
          if (last < 0) {
            // Never got an SSE "ready": start from the newest existing occurrence.
            last = (await api.timeline())[0]?.occurrence_id ?? 0
          }
          for (const ev of await api.events(last)) deliver(ev)
          setStatus('polling')
        } catch {
          setStatus('offline')
        }
      }, 3000)
    }

    if (typeof EventSource === 'undefined') {
      startPolling()
    } else {
      es = new EventSource('/api/stream')
      es.addEventListener('ready', (m) => {
        const { after } = JSON.parse((m as MessageEvent<string>).data) as { after: number }
        if (last < 0) last = after
        failures = 0
        setStatus('live')
      })
      es.addEventListener('occurrence', (m) => deliver(JSON.parse((m as MessageEvent<string>).data) as TimelineEvent))
      es.onerror = () => {
        failures += 1
        if (failures >= 3) {
          es?.close()
          es = null
          startPolling()
        } else {
          setStatus('connecting')
        }
      }
    }

    return () => {
      closed = true
      es?.close()
      if (pollTimer) clearInterval(pollTimer)
    }
  }, [])

  return status
}
