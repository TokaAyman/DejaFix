// Types mirror dejafix/models.py.

export interface Fix {
  id: number
  project: string
  error_message: string
  error_fingerprint: string
  category: string
  cause: string
  fix: string
  commands: string | null
  tags: string[]
  tool_context: string | null
  created_at: string
  last_seen_at: string
  times_seen: number
  worked: boolean | null
  worked_count: number
  failed_count: number
  original_minutes: number | null
}

export interface Occurrence {
  id: number
  fix_id: number
  project: string
  seen_at: string
  tool_context: string | null
  minutes_to_fix: number | null
  saved_by: string | null
}

export interface FixDetail extends Fix {
  occurrences: Occurrence[]
  projects: string[]
}

export interface SearchHit {
  fix: Fix
  score: number
  match: 'exact' | 'near' | 'text' | 'semantic'
  projects: string[]
}

export interface ProjectSummary {
  project: string
  fix_count: number
  occurrence_count: number
  repeats_from_elsewhere: number
  last_activity: string
}

export interface TimelineEvent {
  occurrence_id: number
  seen_at: string
  project: string
  kind: 'new' | 'repeat'
  fix_id: number
  origin_project: string
  error_message: string
  category: string
  cause: string
  fix: string
  times_seen: number
  saved_by: string | null
}

export interface RepeatOffender {
  fix_id: number
  error_message: string
  category: string
  fix: string
  times_seen: number
  projects: string[]
  first_seen: string
  last_seen: string
}

export interface Stats {
  total_fixes: number
  total_projects: number
  total_occurrences: number
  repeats_caught: number
  fixes_this_week: number
  repeats_this_week: number
  minutes_per_repeat: number
  time_saved_minutes: number
  measured_repeats: number
  measured_saved_minutes: number
  top_categories: { category: string; count: number }[]
  weekly: { week_start: string; new: number; repeats: number }[]
}

export interface DigestItem {
  fix_id: number
  error_headline: string
  category: string
  fix: string
  times_in_period: number
  times_total: number
  projects: string[]
}

export interface Digest {
  days: number
  period_start: string
  period_end: string
  errors_logged: number
  new_fixes: number
  repeats_caught: number
  time_saved_minutes: number
  minutes_per_repeat: number
  active_projects: string[]
  top_repeats: DigestItem[]
  new_this_period: DigestItem[]
  suggestions: string[]
  markdown: string
}

export const CATEGORIES =['git', 'auth', 'network', 'build', 'dependency', 'config', 'runtime', 'other']

async function get<T>(path: string, params?: Record<string, string | number | undefined | null>): Promise<T> {
  const qs = new URLSearchParams()
  for (const [k, v] of Object.entries(params ?? {})) {
    if (v !== undefined && v !== null && v !== '') qs.set(k, String(v))
  }
  const url = qs.toString() ? `${path}?${qs}` : path
  const res = await fetch(url)
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.json() as Promise<T>
}

export const api = {
  stats: () => get<Stats>('/api/stats'),
  projects: () => get<ProjectSummary[]>('/api/projects'),
  timeline: (project?: string) => get<TimelineEvent[]>('/api/timeline', { project, limit: 400 }),
  offenders: () => get<RepeatOffender[]>('/api/repeat-offenders', { limit: 8 }),
  digest: (days: number) => get<Digest>('/api/digest', { days }),
  search: (q: string, project?: string, category?: string) =>
    get<SearchHit[]>('/api/search', { q, project, category, limit: 20 }),
  fix: (id: number) => get<FixDetail>(`/api/fixes/${id}`),
  // Read-only by design: fix feedback is recorded by the AI via the mark_fix_result MCP tool.
  events: (after: number) => get<TimelineEvent[]>('/api/events', { after }),
}
