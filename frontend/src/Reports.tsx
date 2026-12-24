import { useState } from 'react'
import { Download, Printer, Save } from 'lucide-react'
import { json, request } from './api.ts'
import { useRecord, useSave } from './shared.tsx'
import type { CaseDetail, ViewProps } from './records.ts'
import type { Evidence } from './Forensics.tsx'
import { Heading, Notice } from './ui.tsx'
import './reports.css'

const titles = { findings: 'Confirmed observations', hypotheses: 'Analyst hypotheses', uncertainty: 'Uncertainties',
  conclusion: 'Conclusion', next_steps: 'Recommended next steps' }
type Sections = Record<keyof typeof titles, string>
import { Leads, type Workflow } from './Workflow.tsx'

interface Report {
  workflow: Workflow
  watchlist: string[]; case: CaseDetail; evidence: Evidence[]; sections: Partial<Sections>; revision: number; at: string
  observations: { id: string; title: string; assessment: string; rules: string[] }[]
  labs: { id: string; lab_id: string; revision: number; scenario: string; completed: boolean }[]
  indicators: { value: string; sources: string[] }[]
  timeline: { id: number; stamp: string | null; category: string; description: string; evidence_id: string;
    original: string; assumption: string; source: string; lab_id: string | null }[]
  indicators_truncated: boolean; truncated: boolean
}

function Draft({ report, onSave, readOnly }: { readOnly: boolean; report: Report; onSave: ViewProps['onSave'] }) {
  const [revision, setRevision] = useState(report.revision)
  const [draft, setDraft] = useState<Sections>({ findings: '', hypotheses: '', uncertainty: '', conclusion: '', next_steps: '', ...report.sections })
  const [editing, edit] = useState(false)
  const [dirty, change] = useState(false)
  const { run, saving, notice } = useSave()
  const item = report.case
  function download(plain = false) {
    const file = plain ? new Blob([document.querySelector('article')!.innerText], { type: 'text/plain' }) : new Blob([JSON.stringify({ ...report, revision, sections: draft }, null, 2)], { type: 'application/json' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(file)
    a.download = 'breachlab-case-' + item.id + (plain ? '.txt' : '.json')
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 2000)
  }
  return <>
    <div className="actions report-actions">
      {!readOnly && <><a className="btn" href={'#/forensics/' + item.id}>Review evidence</a>
      <button className="btn" onClick={() => edit(!editing)}>{editing ? 'Preview' : 'Edit narrative'}</button></>}
      <button className="btn" disabled={dirty} onClick={() => download()}><Download size={15}/>Export JSON</button>
      <button className="btn" disabled={dirty || editing} onClick={() => download(true)}>Export text</button>
      <button className="btn" disabled={dirty} onClick={() => { edit(false); setTimeout(() => window.print(), 100) }}><Printer size={15}/>Print / Save PDF</button>
      {dirty && <button className="btn primary" disabled={saving} onClick={() => void run(async () => {
        const result = await request<{ revision: number }>('cases/' + item.id + '/report', json('PUT', { ...draft, revision }))
        setRevision(result.revision)
        edit(false)
        change(false)
        await onSave('Report saved.')
      })}><Save size={15}/>Save report</button>}
    </div>
    {notice}
    <article className="panel document">
      <span className="label">BreachLab · Investigation report · Revision {revision}</span>
      <h1>{item.name}</h1>
      <p>{item.classification} · {item.status} · Opened {item.created_at}</p>
      <p className="mono">{item.id} · Snapshot {report.at}</p>
      <h2>Incident summary</h2><p>{item.description || 'No description recorded.'}</p>
      {report.evidence.some(e => e.integrity === 'Mismatch') && <Notice error>Evidence integrity mismatch. Treat associated events as unverified and inspect custody history.</Notice>}
      {report.labs.length > 0 && <Notice>This report includes synthetic exercises. Simulated events are identified below.</Notice>}
      {(Object.keys(titles) as (keyof Sections)[]).map(key => <section key={key}>
        <h2>{titles[key]}</h2>
        {editing ? <textarea aria-label={titles[key]} rows={3} maxLength={5000} value={draft[key]} onChange={e => {
          setDraft({ ...draft, [key]: e.target.value }); change(true)
        }}/> : <p>{draft[key] || 'No statement recorded.'}</p>}
      </section>)}
      <h2>Analyst notes</h2><p>{item.notes || 'No notes recorded.'}</p>
      <h2>Evidence inventory · {report.evidence.length}</h2>
      {report.evidence.map(e => <section className="entry" key={e.id}>
        <strong>{e.lab_id && '[Simulation] '}{e.name}</strong>
        <p>{e.source} · {e.origin} · {e.created_at} · {e.size} bytes · {e.phase} · {e.integrity ?? 'Checked at import'}</p>
        <p className="mono">{e.id} · SHA-256 {e.sha256}</p>
      </section>)}
      <h2>Exercise history · {report.labs.length}</h2>
      {report.labs.map(l => <p key={l.id}>{readOnly ? l.scenario : <a href={'#/range/' + l.lab_id}>{l.scenario} · v{l.revision}</a>} · {l.completed ? 'Complete' : 'Review'} · {l.id}</p>)}
      <h2>Email triage · {report.observations.length}</h2>
      {report.observations.map(o => <p key={o.id}>{o.title} · {o.assessment} · {o.rules.join(', ')} · {o.id}</p>)}
      {report.watchlist.length > 0 && <Notice>Current offline watchlist matches · {report.watchlist.join(', ')}</Notice>}
      <Leads data={report.workflow} report/>
      <h2>Indicators · {report.indicators.length}</h2>
      <p>Up to 1,000 host, file, hash or event values with source IDs. Shared values alone do not prove a connection.</p>
      {report.indicators_truncated && <Notice>Some indicators or source links were omitted. Review the full timeline before drawing conclusions.</Notice>}
      {report.indicators.map(i => <p className="mono" key={i.value}>{i.value} · {i.sources.join(', ')}</p>)}
      <h2>Indexed timeline · UTC</h2>
      <p>Build the timeline in Forensics after each import, then reopen this report. {report.truncated && 'Only the first 500 events are included.'}</p>
      {report.timeline.map(e => <section key={e.id} className="entry"><strong>{e.lab_id && '[Simulation] '}{e.stamp ?? 'Unknown time'} · {e.category}</strong>
        <p>{e.description}</p><p>Source · {e.source} · {e.evidence_id} · {e.original} {e.assumption}</p></section>)}
    </article>
  </>
}

function ReportView({ id, onSave, readOnly }: { readOnly: boolean; id: string; onSave: ViewProps['onSave'] }) {
  const { data, error } = useRecord<Report>('cases/' + id + '/report')
  return error ? <Notice error>{error}</Notice> : data ? <Draft readOnly={readOnly} report={data} onSave={onSave}/> : <p>Compiling report…</p>
}

export function Reports({ workspace, id, onSave }: ViewProps & { id: string }) {
  const readOnly = workspace.role === 'reviewer'
  const current = id ? workspace.cases.find(c => c.id === id) : workspace.cases[0]
  if (id && !current) return <Notice error>Unknown case. <a href="#/reports">Select a report</a></Notice>
  return <>
    <Heading title="Reports" description={readOnly ? 'Read-only access to case reports.' : 'Review the snapshot and save your narrative before exporting.'}>
      {!readOnly && <a href="#/investigations">Investigations →</a>}
    </Heading>
    {current ? <>
      <label className="report-picker">Investigation<select value={current.id} onChange={e => { location.hash = '#/reports/' + e.target.value }}>
        {workspace.cases.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
      </select></label>
      <ReportView readOnly={readOnly} key={current.id} id={current.id} onSave={onSave}/>
    </> : <div className="empty panel">{readOnly ? 'No case reports.' : <a href="#/investigations/new">Start an investigation to create a report →</a>}</div>}
  </>
}
