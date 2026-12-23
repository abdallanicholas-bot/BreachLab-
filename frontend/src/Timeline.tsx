import { useState } from 'react'
import { Clock, GitFork, X } from 'lucide-react'
import { request } from './api.ts'
import { SearchInput, useRecord, useSave } from './shared.tsx'
import { Relations } from './Relations.tsx'
import { Notice } from './ui.tsx'

interface EventRow {
  id: number; lab_id: string | null; stamp: string | null; original: string; assumption: string; source: string; ordinal: number
  description: string; actor: string; host: string; pid: string; parent: string; indicator: string; category: string
}
interface Page { rows: EventRow[]; total: number; counts: Record<string, number>; sources: Record<string, string> }
type Pick = (id: number) => void

function Time({ event }: { event: EventRow }) {
  return <time className="mono">{event.stamp?.slice(0, 23).replace('T', ' ') ?? 'Time unknown'}</time>
}

function EventDetail({ path, id, pick, filter }: { path: string; id: number; pick: Pick; filter: (q: string) => void }) {
  const { data, error } = useRecord<{ item: EventRow; related: (EventRow & { reason: string })[] }>(path + '/' + id)
  if (!data) return error ? <Notice error>{error}</Notice> : <p>Loading event…</p>
  const item = data.item
  return <section className="panel block event-detail">
    <div className="panel-head"><h2>Event {item.id}</h2><button aria-label="Close details" onClick={() => pick(0)}><X size={16}/></button></div>
    <Time event={item}/><p>Original · {item.original || 'Missing'} {item.assumption}</p>
    <p>{item.source} · Record {item.ordinal} · {item.category}</p>
    <p className="mono">{item.description}</p>
    {item.pid && <p>PID {item.pid} · Parent {item.parent || 'unknown'}</p>}
    {[item.actor, item.host, item.indicator].map((v, i) => v && <button className="entity" key={i} onClick={() => filter(v)}>
      {['Actor', 'Host', 'Indicator'][i]} · {v} →</button>)}
    <h3>Possible relationships</h3>
    <p>Shared fields within 15 minutes suggest leads. They do not establish causation.</p>
    <Relations center={id} rows={data.related} pick={pick} />
    {!data.related.length && <p>No matching events.</p>}
    {data.related.map(row => <button className="event" key={row.id} onClick={() => pick(row.id)}>
      <Time event={row}/><b>{row.source} · {row.reason}</b>{row.description}
    </button>)}
  </section>
}

function Processes({ rows, pick }: { rows: EventRow[]; pick: Pick }) {
  const processes = rows.filter(r => r.pid)
  const children = (r: EventRow) => processes.filter(c => c.host === r.host && c.parent === r.pid && c.id !== r.id)
  const seen = new Set<number>()
  function branch(r: EventRow): React.ReactNode {
    if (seen.has(r.id)) return null
    seen.add(r.id)
    return <li key={r.id}><button className="entity" onClick={() => pick(r.id)}>
      <GitFork size={14}/>{r.host} · PID {r.pid} · {r.description.slice(0, 80)}
    </button><ul>{children(r).map(branch)}</ul></li>
  }
  return <div className="block"><p>Process relationships on this page, grouped by host and reported parent ID. IDs can be reused.</p>
    {!processes.length && <p>No process identifiers on this page.</p>}
    <ul className="processes">{processes.filter(r => !processes.some(p => p.host === r.host && p.pid === r.parent)).map(branch)}{processes.map(branch)}</ul>
  </div>
}

export function Timeline({ id }: { id: string }) {
  const [q, setQ] = useState('')
  const [category, setCategory] = useState('')
  const [source, setSource] = useState('')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [offset, setOffset] = useState(0)
  const [selected, pick] = useState(0)
  const [tree, showTree] = useState(false)
  const [status, setStatus] = useState('')
  const [revision, refresh] = useState(0)
  const { saving, run, notice } = useSave()
  const path = 'cases/' + id + '/events'
  const params = new URLSearchParams({ q, category, source, start, end: end && end + ':59.999+00:00',
    offset: String(offset), v: String(revision) })
  const { data, error } = useRecord<Page>(path + '?' + params)
  function search(value: string) { setQ(value); setOffset(0) }
  function reset(value = '') { setCategory(''); setSource(''); setStart(''); setEnd(''); search(value); showTree(false) }
  const total = data?.total ?? 0
  return <>
    <div className="panel block">
      <div className="actions">
        <p>Index unprocessed sources in this case. Dates display in UTC.</p>
        <button className="btn primary" disabled={saving} onClick={() => void run(async () => {
          const output = await request<{ added: number; warnings: string[] }>(path, { method: 'POST' })
          setStatus([output.added + ' events added', ...output.warnings].join(' · '))
          refresh(revision + 1)
          reset()
        })}><Clock size={16}/>{saving ? 'Indexing…' : 'Build timeline'}</button>
      </div>
      {status && <Notice>{status}</Notice>}{notice}{error && <Notice error>{error}</Notice>}
      <div className="category-bars">{Object.entries(data?.counts ?? {}).map(([label, count]) =>
        <button key={label} aria-pressed={category === label} onClick={() => { setCategory(category === label ? '' : label); setOffset(0) }}>
          {label} · {count}
          <svg viewBox="0 0 100 4" width="100%" height="5" preserveAspectRatio="none">
            <rect width="100" height="4" fill="#2c3848"/><rect width={100 * count / Math.max(...Object.values(data!.counts))} height="4" fill="currentColor" />
          </svg>
        </button>)}</div>
      <div className="filters">
        <SearchInput placeholder="Search events" value={q} onChange={search}/>
        <select aria-label="Evidence source" value={source} onChange={e => { setSource(e.target.value); setOffset(0) }}>
          <option value="">All sources</option>
          {Object.entries(data?.sources ?? {}).map(([key, name]) => <option key={key} value={key}>{name} · {key.slice(0, 6)}</option>)}
        </select>
        <label>From UTC<input type="datetime-local" value={start} onChange={e => { setStart(e.target.value); setOffset(0) }}/></label>
        <label>Through UTC<input type="datetime-local" value={end} onChange={e => { setEnd(e.target.value); setOffset(0) }}/></label>
        <button className="btn" onClick={() => reset()}>Reset</button>
      </div>
    </div>
    <div className={selected ? 'timeline-split' : ''}>
      <section className="panel">
        <div className="panel-head"><h2>{total} events</h2><button className="btn" onClick={() => showTree(!tree)}>{tree ? 'Chronology' : 'Process tree'}</button></div>
        {tree ? <Processes rows={data?.rows ?? []} pick={pick}/> : <div className="chronology">
          {!total && <div className="empty"><p>No events yet. Build the timeline or adjust the filters.</p></div>}
          {data?.rows.map(row => <button className="event" aria-pressed={selected === row.id} onClick={() => pick(row.id)} key={row.id}>
            <span><Time event={row}/> · {row.lab_id && '[Simulation] '}{row.category} · {row.source}</span>
            <span>{row.description.slice(0, 220)}</span>
          </button>)}
        </div>}
        {total > 60 && <div className="pager">
          <button disabled={!offset} onClick={() => setOffset(offset - 60)}>Previous</button>
          {offset + 1}–{Math.min(total, offset + 60)}
          <button disabled={offset + 60 >= total} onClick={() => setOffset(offset + 60)}>Next</button>
        </div>}
      </section>
      {selected > 0 && <EventDetail key={selected} path={path} id={selected} pick={pick} filter={reset} />}
    </div>
  </>
}
