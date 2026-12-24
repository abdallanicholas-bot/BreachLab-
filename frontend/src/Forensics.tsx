import { useState } from 'react'
import { FileCheck2, Plus, Upload } from 'lucide-react'
import { json, request } from './api.ts'
import { formatTime, type ViewProps } from './records.ts'
import { useRecord, useSave, SearchInput } from './shared.tsx'
import { Heading, Notice } from './ui.tsx'
import { Retention } from './Retention.tsx'
import { Graph } from './Graph.tsx'
import { Timeline } from './Timeline.tsx'
import './forensics.css'

export interface Evidence {
  id: string; name: string; origin: string; source: string; created_at: string; sha256: string
  phase: string; size: number; integrity: string | null; analysis_id: string | null; lab_id: string | null
}
type Chain = { id: number; stamp: string; action: string; detail: string; actor: string }

function History({ item, refresh, workspace }: ViewProps & { item: Evidence; refresh: () => void }) {
  const [version, setVersion] = useState(0)
  const path = 'evidence/' + item.id
  const { data, error } = useRecord<{ events: Chain[] }>(path + '/history?v=' + version)
  const { run, saving, notice } = useSave()
  const [text, setText] = useState('')
  return <div className="chain">
    <p>{item.origin || 'No acquisition details recorded'} · {item.size.toLocaleString()} bytes</p>
    <p className="mono">ID · {item.id}<br/>SHA-256 · {item.sha256}</p>
    <div className="actions">
      {item.analysis_id && <a className="btn" href={'#/phishing/' + item.analysis_id}>Email analysis</a>}
      {item.lab_id && <a className="btn" href={'#/range/' + item.lab_id}>Source lab</a>}
      <button className="btn" disabled={saving || item.phase === 'Removed'} onClick={() => void run(async () => {
        await request(path + '/verify', { method: 'POST' })
        setVersion(v => v + 1)
        refresh()
      })}><FileCheck2 size={16}/>Verify SHA-256</button>
    </div>
    {workspace.operator && <Retention item={item} refresh={() => { setVersion(v => v + 1); refresh() }}/>}
    {item.integrity === 'Mismatch' && <Notice error>Stored bytes differ from the import digest. Stop analysis and review the source.</Notice>}
    <form className="tools" onSubmit={e => {
      e.preventDefault()
      void run(async () => {
        await request(path + '/notes', json('POST', { text }))
        setText('')
        setVersion(v => v + 1)
      })
    }}>
      <input aria-label="Custody note" maxLength={2000} placeholder="Record a custody action or observation" value={text} onChange={e => setText(e.target.value)} />
      <button className="btn" disabled={saving || !text.trim()}>Append note</button>
    </form>
    {notice}{error && <Notice error>{error}</Notice>}
    <h3>Chain of custody</h3>
    {[...(data?.events ?? [])].reverse().map(event => <div className="entry" key={event.id}>
      <strong>{event.action}</strong> · {event.actor} · {formatTime(event.stamp, workspace.preferences)}
      <p>{event.detail}</p>
    </div>)}
  </div>
}

function Inventory({ id, focus, ...props }: ViewProps & { id: string;focus:string }) {
  const [version, setVersion] = useState(0)
  const [opened, setOpened] = useState<Set<string>>(new Set())
  const [query, setQuery] = useState(focus)
  const path = 'cases/' + id + '/evidence'
  const { data, error } = useRecord<{ items: Evidence[] }>(path + '?v=' + version)
  const { run, saving, notice } = useSave()
  const refresh = () => setVersion(v => v + 1)
  const shown = data?.items.filter(item => [item.name, item.origin, item.id, item.sha256, item.source]
    .some(field => field.toLowerCase().includes(query.toLowerCase().trim())))
  return <>
    <form className="panel block" onSubmit={e => {
      e.preventDefault()
      const form = e.currentTarget
      const fields = new FormData(form)
      const file = fields.get('file') as File
      void run(async () => {
        if (file.size > 2097152) throw Error('Maximum file size is 2 MiB.')
        await request(path, { method: 'POST', body: file, headers: {
          'X-Filename': encodeURIComponent(file.name), 'X-Origin': encodeURIComponent(String(fields.get('origin'))),
        } })
        form.reset()
        setQuery('')
        refresh()
        await props.onSave('Evidence preserved and linked.')
      })
    }}>
      <h2>Import evidence</h2>
      <p>UTF-8 LOG, TXT, CSV, JSON, JSONL, Windows EVTX, REG, browser SQLite or EML · 2 MiB maximum. Original bytes stay on this computer.</p>
      <div className="pair">
        <label>Source file<input type="file" name="file" accept=".log,.txt,.csv,.json,.jsonl,.eml,.evtx,.reg,.db,.sqlite" required /></label>
        <label>Acquired from<input name="origin" placeholder="Device, collector or source export" required maxLength={500} /></label>
      </div>
      {notice}
      <div className="actions"><button disabled={saving} className="btn primary"><Upload size={16}/>Import evidence</button></div>
    </form>
    <section className="panel">
      <div className="panel-head"><h2>Evidence inventory · {data?.items.length ?? 0}</h2>
        <SearchInput placeholder="Search evidence, source or digest" value={query} onChange={setQuery}/></div>
      {error && <Notice error>{error}</Notice>}
      {shown?.length === 0 && <div className="empty"><p>{query ? 'No matching items.' : 'Import a source or link an email to this case.'}</p></div>}
      {shown?.map(item => <details key={item.id} className="evidence" onToggle={e => {
        if (e.currentTarget.open) setOpened(previous => new Set(previous).add(item.id))
      }}>
        <summary>{item.name} {item.phase !== 'Active' && ' · ' + item.phase + ' '} <span className={'tag ' + (item.integrity === 'Mismatch' ? 'coral' : item.integrity ? 'mint' : '')}>
          {item.integrity ?? 'Checked at import'}</span>
          <small>{item.source} · {formatTime(item.created_at, props.workspace.preferences)}</small>
        </summary>
        {opened.has(item.id) && <History {...props} item={item} refresh={refresh} />}
      </details>)}
    </section>
  </>
}

export function Forensics({ id, ...props }: ViewProps & { id: string }) {
  const [tab, view] = useState('Evidence')
  const [focus, setFocus] = useState('')
  const [event,pick] = useState(0)
  const cases = props.workspace.cases
  const selected = id ? cases.find(row => row.id === id) : cases[0]
  if (id && !selected) return <Notice error>Unknown case. <a href="#/forensics">Select an investigation</a></Notice>
  return <>
    <Heading title="Forensics" description="Preserve original evidence and review its handling history.">
      <a className="btn" href="#/investigations/new"><Plus size={16} />New investigation</a>
    </Heading>
    {!selected ? <div className="panel empty"><h2>Create an investigation to collect evidence</h2></div> : <>
      <div className="case-bar"><label>Investigation<select value={selected.id} onChange={e => { location.hash = '#/forensics/' + e.target.value }}>
        {cases.map(c => <option value={c.id} key={c.id}>{c.name}</option>)}
      </select></label>
        <a href={'#/reports/' + selected.id}>Case report →</a>
        <a href={'#/investigations/' + selected.id}>Case notes →</a>
      </div>
      <div className="switch forensic-tabs">{['Evidence','Timeline','Files','Accounts','Browser','Registry','Graph'].map(name=>
        <button key={name} aria-pressed={tab===name} onClick={()=>{view(name);pick(0);setFocus('')}}>{name}</button>)}</div>
      {tab==='Evidence' ? <Inventory key={selected.id+focus} focus={focus} {...props} id={selected.id} /> :
        tab==='Graph' ? <Graph key={selected.id} id={selected.id} open={n=>{pick(n);view('Timeline')}} evidence={n=>{setFocus(n);view('Evidence')}}/> :
          <Timeline key={selected.id+tab} id={selected.id} initial={tab==='Files'?'File':tab==='Accounts'?'Authentication':tab==='Timeline'?'':tab} event={event}/>}
    </>}
  </>
}
