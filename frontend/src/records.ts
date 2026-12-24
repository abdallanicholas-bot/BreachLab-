export const statuses = ['Open', 'In review', 'Closed'] as const
export const classifications = ['Phishing', 'Unauthorized access', 'Malware', 'Data exposure', 'Other'] as const

export interface Preferences {
  density: 'Comfortable' | 'Compact'
  time_zone: 'Local' | 'UTC'
  show_activity: boolean
}
export interface Summary {
  id: string
  name: string
  classification: typeof classifications[number]
  status: typeof statuses[number]
  updated_at: string
  created_at: string
  evidence_count: number
}
export interface CaseDetail extends Omit<Summary, 'evidence_count'> {
  notes: string
  description: string
  revision: number
  analyses: Analysis[]
}
export interface Analysis {
  id: string
  title: string
  assessment: string
  created_at: string
  source: string
  evidence_id: string
}
export interface Workspace {
  role: string
  name: string
  guide: 'new' | 'existing' | 'skipped' | 'finished' | 'active'
  totals: { indicators: number; high: number; events: number }
  desktop?: boolean
  operator?: boolean
  protected?: boolean
  providers: Record<string,string[]>
  reputation: boolean
  storage: string
  schema: number
  evidence_count: number
  labs: { id: string; name: string; revision: number; updated_at: string }[]
  cases: Summary[]
  analyses: Analysis[]
  preferences: Preferences
  activity: { id: number; created_at: string; action: string; target: string; actor: string }[]
}
export interface ViewProps {
  workspace: Workspace
  onSave: (message: string, route?: string) => Promise<void>
}

export function formatTime(timestamp: string, prefs: Preferences): string {
  const utc = prefs.time_zone === 'UTC'
  return new Intl.DateTimeFormat('en-US', {
    month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit',
    hourCycle: 'h23', timeZone: utc ? 'UTC' : undefined,
  }).format(new Date(timestamp)) + (utc ? ' UTC' : '')
}

export function filterCases(rows: Summary[], query: string, status: string) {
  const q = query.trim().toLowerCase()
  return rows.filter(row => (!status || status === row.status) &&
    [row.name, row.classification, row.id].some(field => field.toLowerCase().includes(q)))
}
