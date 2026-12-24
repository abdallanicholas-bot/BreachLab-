import { useState } from 'react'
import { EmailTable } from './mail/EmailTable.tsx'
import { ArrowLeft, FolderOpen, Plus, Save } from 'lucide-react'
import { request, json } from './api.ts'
import { Heading, Notice } from './ui.tsx'
import { DataTable, SearchInput, useRecord, useSave } from './shared.tsx'
import {
  classifications, filterCases, formatTime, statuses, type CaseDetail, type Summary, type ViewProps,
} from './records.ts'

export function NewCase() {
  return <a className="btn primary" href="#/investigations/new"><Plus size={17} />New investigation</a>
}

export function CaseTable({ items, recent = false, prefs }: {
  items: Summary[]; recent?: boolean; prefs: ViewProps['workspace']['preferences']
}) {
  return <DataTable label="Investigations" items={items} link={row => '#/investigations/' + row.id}
    columns={[
      ['Investigation', row => <><FolderOpen size={16} />{row.name}</>],
      ['Classification', row => row.classification],
      ['Status', row => <span className={'tag ' + (row.status === 'Open' ? 'mint' : row.status === 'In review' ? 'gold' : '')}>{row.status}</span>],
      [recent ? 'Evidence' : 'Last updated', row => recent ? row.evidence_count : formatTime(row.updated_at, prefs)],
    ]}
    empty={recent ? <>
      <FolderOpen size={30} />
      <h3>No investigations yet</h3>
      <p>Start a case to keep your findings and notes together.</p>
      <a href="#/investigations/new">Create your first investigation →</a>
    </> : <p>No investigations match these filters.</p>} />
}

export function CaseIndex({ workspace }: ViewProps) {
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('')
  const rows = filterCases(workspace.cases, query, status)
  return <>
    <Heading title="Investigations" description="Organize incident details and track work through review."><NewCase /></Heading>
    <section className="panel">
      <div className="tools">
        <SearchInput placeholder="Search cases, classifications or IDs" value={query} onChange={setQuery} />
        <select value={status} onChange={e => setStatus(e.target.value)} aria-label="Filter by status">
          <option value="">All statuses</option>
          {statuses.map(value => <option key={value}>{value}</option>)}
        </select>
      </div>
      <CaseTable key={query + status} items={rows} prefs={workspace.preferences} recent={!workspace.cases.length} />
    </section>
  </>
}

import { CaseWorkflow } from './Workflow.tsx'

export function CaseEditor({ id, workspace, onSave }: ViewProps & { id: string }) {
  const isNew = id === 'new'
  const { data, error } = useRecord<CaseDetail>(isNew ? null : 'cases/' + id)
  const { run, saving, notice } = useSave()
  if (error) return <Notice error>{error}</Notice>
  if (!isNew && !data) return <p>Opening investigation…</p>

  return <>
    <a className="back" href="#/investigations"><ArrowLeft size={15} /> Investigations</a>
    <Heading title={data?.name ?? 'New investigation'}
      description={data ? 'Opened ' + formatTime(data.created_at, workspace.preferences) : 'Start a local case. You can add more details as you investigate.'} />
    {data && <section className="panel">
      <div className="panel-head"><h2>Linked email evidence · {data.analyses.length}</h2>
        <a href={'#/reports/' + id}>Case report →</a>
        <a href={'#/forensics/' + id}>Evidence inventory →</a>
        <a href="#/phishing">Open phishing analysis →</a>
      </div>
      {data.analyses.length > 0 && <EmailTable items={data.analyses} prefs={workspace.preferences} />}
    </section>}
    {data && <CaseWorkflow id={id}/>}
    <form className="panel editor" onSubmit={event => {
      event.preventDefault()
      const values = Object.fromEntries(new FormData(event.currentTarget))
      void run(async () => {
        const path = isNew ? 'cases' : 'cases/' + id
        const body = data ? { ...values, revision: data.revision } : values
        await request(path, json(isNew ? 'POST' : 'PUT', body))
        await onSave(isNew ? 'Investigation created.' : 'Investigation updated.', 'investigations')
      })
    }}>
      <label>Case name<input name="name" maxLength={120} required pattern=".*\S.*" placeholder="A short description of the incident" defaultValue={data?.name} /></label>
      <div className="pair">
        <label>Classification<select name="classification" defaultValue={data?.classification ?? 'Phishing'}>
          {classifications.map(value => <option key={value}>{value}</option>)}
        </select></label>
        <label>Status<select name="status" defaultValue={data?.status}>
          {statuses.map(value => <option key={value}>{value}</option>)}
        </select></label>
      </div>
      <label>Description<textarea rows={3} name="description" maxLength={2000} defaultValue={data?.description} placeholder="What happened and who was affected?" /></label>
      <label>Analyst notes<textarea rows={5} name="notes" maxLength={8000} defaultValue={data?.notes} placeholder="Record observations, hypotheses and next steps separately." /></label>
      {data && <p className="mono">Case ID · {data.id}</p>}
      {notice}
      <div className="actions">
        <a className="btn" href="#/investigations">Cancel</a>
        <button className="btn primary" disabled={saving}><Save size={16} />{isNew ? 'Create investigation' : 'Save changes'}</button>
      </div>
    </form>
  </>
}
