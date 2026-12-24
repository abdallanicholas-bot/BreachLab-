import { useState, type ReactNode } from 'react'
import { ArrowLeft, Download, FolderOpen, Link2, Paperclip, ShieldAlert } from 'lucide-react'
import { json, request } from '../api.ts'
import { formatTime, type ViewProps } from '../records.ts'
import { SearchInput, useRecord, useSave } from '../shared.tsx'
import { Heading, Notice } from '../ui.tsx'
import { FileDetails, Reputation, type Artifact } from './Inspect.tsx'
import type { Indicator } from '../Inventory.tsx'
import { Verdict } from './EmailTable.tsx'

interface Report {
  lab_id?: string
  watchlist: string[]
  id: string
  name: string
  source: string
  created_at: string
  version: string
  size: number
  sha256: string
  evidence_id: string
  cases: { id: string; name: string }[]
  result: {
    subject: string; sender: string; to: string; cc: string; reply_to: string; date: string
    body: string; assessment: string; headers: [string, string][]
    authentication: Record<string, string[]>
    findings: { title: string; detail: string; next_step: string; severity: string; level:string; confidence:string; timestamp:string; source:string }[]
    limitations: string[]
    urls: { display: string; host: string; flags: string[] }[]
    attachments: Artifact[]
  }
}

function Fields({ rows }: { rows: [string, ReactNode][] }) {
  return <dl className="fields">
    {rows.map(([name, value], i) => <div key={i}><dt>{name}</dt><dd>{value || '—'}</dd></div>)}
  </dl>
}

function download(report: Report) {
  const file = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(file)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = 'breachlab-analysis-' + report.id + '.json'
  anchor.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function LinkCase({ report, workspace, onSave }: ViewProps & { report: Report }) {
  const { run, saving, notice } = useSave()
  const remaining = workspace.cases.filter(item => !report.cases.some(link => link.id === item.id))
  const [choice, setChoice] = useState(workspace.guide === 'active' ? 'new' : remaining[0]?.id ?? 'new')
  const [name, setName] = useState('')
  async function link() {
    const selected = choice === 'new'
      ? await request<{ id: string }>('cases?analysis_id=' + report.id, json('POST', { name, classification: 'Phishing' }))
      : await request<{ id: string }>('analyses/' + report.id + '/cases/' + choice, { method: 'PUT' })
    await onSave('Email linked to investigation.', 'investigations/' + selected.id)
  }
  return <section className="panel block">
    <h2>Investigations</h2>
    {report.cases.map(item => <a className="case-link" key={item.id} href={'#/investigations/' + item.id}><FolderOpen size={15} />{item.name}</a>)}
    <form className="link-form" onSubmit={e => { e.preventDefault(); void run(link) }}>
      <label>Link this email to
        <select value={choice} onChange={e => setChoice(e.target.value)}>
          <option value="new">A new investigation</option>
          {remaining.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}
        </select>
      </label>
      {choice === 'new' && <label>Investigation name
        <input required value={name} maxLength={120} onChange={e => setName(e.target.value)} />
      </label>}
      {notice}
      <button className="btn primary" disabled={saving || (choice === 'new' && !name.trim())}>
        <Link2 size={16} />{choice === 'new' ? 'Create and link' : 'Link to investigation'}
      </button>
    </form>
  </section>
}

function Findings({ report }: { report: Report['result'] }) {
  return <>
    <div className="assessment"><Verdict value={report.assessment} />
      <p>These checks use message content only. A single flag cannot establish intent. A message with no flags can still be harmful.</p>
    </div>
    {report.limitations.length > 0 && <Notice>{report.limitations.join(' ')}</Notice>}
    {report.findings.map((f, i) => <div className="finding" key={i}>
      <h3><ShieldAlert size={16} /> {f.title} <Verdict value={f.severity} /></h3>
      <p>{f.level} severity · {f.confidence} confidence · {f.source} · {f.timestamp}</p>
      <p>{f.detail}</p><p><b>Next step</b> {f.next_step}</p>
    </div>)}
    <h3>Reported authentication</h3>
    <div className="auth">{Object.entries(report.authentication).map(([name, values]) =>
      <div key={name}><span className="label">{name}</span>
        <strong>{values.join(' · ') || 'Not reported'}</strong></div>)}
    </div>
    <p>Read from Authentication-Results headers. These claims can be forged. Confirm them with the receiving gateway.</p>
  </>
}

function Details({ report, enabled }: { report: Report['result']; enabled: boolean }) {
  const [tab, setTab] = useState('Findings')
  const [query, setQuery] = useState('')
  const filteredHeaders = report.headers.filter(pair => pair.join(' ').toLowerCase().includes(query.toLowerCase()))
  const tabs = [
    ['Findings', report.findings.length], ['Body', null], ['Headers', report.headers.length],
    ['URLs', report.urls.length], ['Attachments', report.attachments.length],
  ] as const
  return <section className="panel">
    <div className="tabs">{tabs.map(([name, count]) => <button key={name} aria-pressed={tab === name} onClick={() => setTab(name)}>
      {name}{count !== null && <span>{count}</span>}
    </button>)}</div>
    <div className="detail">
      {tab === 'Findings' && <Findings report={report} />}
      {tab === 'Body' && <><p>Extracted text from plain and HTML parts. Alternative versions may repeat. Web links are defanged.</p>
        <pre>{report.body || 'No readable text was extracted.'}</pre></>}
      {tab === 'Headers' && <>
        <SearchInput placeholder="Filter headers by name or value" value={query} onChange={setQuery} />
        {filteredHeaders.length ? <Fields rows={filteredHeaders} /> : <p>No matching headers.</p>}
        <p>Decoded header values in source order. Duplicates are retained.</p>
      </>}
      {tab === 'URLs' && <>
        <p>HTTP and HTTPS references are shown as inert text. No DNS, redirect or reputation checks were made.</p>
        {!report.urls.length && <p>No web links extracted.</p>}
        {report.urls.map((url, i) => <div className="finding" key={i}>
          <h3><Link2 size={16} />{url.host || 'Unrecognized host'}</h3>
          <code>{url.display}</code><p>{url.flags.join(' · ') || 'No structural flags'}</p>
          {enabled && <Reputation value={url.host} />}
        </div>)}
      </>}
      {tab === 'Attachments' && <>
        <p>Hashes cover decoded attachment bytes. Names and declared MIME types come from the message and may be misleading.</p>
        {!report.attachments.length && <p>No attachments extracted.</p>}
        {report.attachments.map((item, i) => <div className="finding" key={i}>
          <h3><Paperclip size={16} />{item.name}</h3>
          <FileDetails item={item} enabled={enabled} />
        </div>)}
      </>}
    </div>
  </section>
}

function Previous({ evidence, linked }:{evidence:string;linked:Report['cases']}) {
  const { data, error }=useRecord<{rows:Indicator[];more:boolean}>('indicators?evidence='+evidence)
  const rows=data?.rows.flatMap(i=>i.cases.filter(c=>!linked.some(t=>t.id===c.id)).map(c=>({i,c})))
  if(error) return <Notice error>{error}</Notice>
  if(!rows?.length) return null
  return <section className="panel block"><h2>Related investigations</h2>
    <p>Shared values from previous records. Low confidence until corroborated.</p>
    {rows.slice(0,12).map(({i,c})=><div key={i.id+c.id} className="entry">
      <a href={'#/investigations/'+c.id}>{c.name} →</a>
      <p>{i.sources} · <a href={'#/intelligence/'+i.id}>{i.value}</a></p>
    </div>)}
  </section>
}

export function Review({ id, ...props }: ViewProps & { id: string }) {
  const { data, error } = useRecord<Report>('analyses/' + id)
  if (error) return <Notice error>{error}</Notice>
  if (!data) return <p>Opening analysis…</p>
  const report = data.result
  return <>
    <a className="back" href="#/phishing"><ArrowLeft size={15} /> Phishing analysis</a>
    <Heading title="Email analysis" description={'Saved ' + formatTime(data.created_at, props.workspace.preferences)}>
      <button className="btn" onClick={() => download(data)} title="Contains message content and indicators"><Download size={16} />Export JSON</button>
    </Heading>
    <div className="review">
      <div>
        <section className="panel block">
          <h2>{report.subject}</h2>
          {data.watchlist.length > 0 && <Notice>Current local watchlist matches · {data.watchlist.join(', ')}</Notice>}
          <Fields rows={[
            ['From', report.sender], ['Reply-To', report.reply_to], ['To', report.to], ['Cc', report.cc], ['Message date', report.date],
          ]} />
        </section>
        <Details report={report} enabled={props.workspace.reputation} />
      </div>
      <div>
        <LinkCase {...props} report={data} />
        <Previous evidence={data.evidence_id} linked={data.cases}/>
        <section className="panel block">
          <h2>Source evidence</h2>
          {data.lab_id && <a href={'#/range/' + data.lab_id}>Simulated · Open lab →</a>}
          <p>{data.name} · {data.size.toLocaleString()} bytes</p>
          <span className="label">SHA-256</span><code>{data.sha256}</code>
          <span className="label">Evidence ID</span><code>{data.evidence_id}</code>
          <p>Verified at import · {data.version}</p>
        </section>
      </div>
    </div>
  </>
}
