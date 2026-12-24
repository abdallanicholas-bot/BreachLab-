import { useState } from 'react'
import { json, request } from './api.ts'
import type { ViewProps } from './records.ts'
import { useRecord, useSave } from './shared.tsx'
import { Notice } from './ui.tsx'

interface Lead {
  id:number;kind:string;value:string;severity:string;context:string;sources:string;actor:string;confidence:string
  report?: {provider:string;at:string;summary:string}; others:{id:string;name:string}[]
}
type Progress = { name:string; steps:boolean[]; revision:number; findings:string; actor:string; stamp:string }
export type Workflow = { items:Lead[]; more:boolean; progress:Progress[] }

export function Attach({ kind,value,context,workspace,onSave }:ViewProps & {kind:string;value:string;context:string}) {
  const [open,toggle]=useState(false)
  const [target,choose]=useState('new')
  const { run,saving,notice }=useSave()
  return <details className="block" onToggle={e=>{if(e.currentTarget.open)toggle(true)}}>
    <summary>Link to a case</summary>
    {open && <form className="block" onSubmit={e=>{
      e.preventDefault()
      const fields=Object.fromEntries(new FormData(e.currentTarget))
      void run(async()=>{
        const result=await request<{case:string}>('cases/'+target+'/indicators',json('POST',{kind,value,...fields}))
        await onSave('Intelligence linked.','investigations/'+result.case)
      })
    }}>
      <label>Destination case<select value={target} onChange={e=>choose(e.target.value)}>
        <option value="new">New investigation</option>
        {workspace.cases.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}
      </select></label>
      {target==='new' && <label>Investigation title<input name="name" maxLength={120} required defaultValue={kind+' investigation'}/></label>}
      <label>Context for report<textarea rows={4} name="context" defaultValue={context.slice(0,4000)} maxLength={4000}/></label>
      <p>This saves the value and your context, including any URL parameters, in local case records.</p>
      <button className="btn primary" disabled={saving}>Save case link</button>{notice}
    </form>}
  </details>
}

export function Leads({ data, report=false }:{data:Workflow;report?:boolean}) {
  return <>
    <h2>Indicator leads</h2>
    <p>Exact matches across cases are possible leads. Confidence describes the association, not intent.</p>
    {!data.items.length&&<p>No indicators linked yet.</p>}
    {data.items.map(i=><section key={i.id} className="entry">
      <strong>{i.kind} · {report?i.value:<a href={'#/intelligence/'+i.id}>{i.value}</a>} · {i.severity}</strong>
      {i.sources&&<p>Evidence · {i.sources}</p>}
      {i.context&&<p>Analyst context · {i.actor} · {i.context}</p>}
      {i.report&&<p>Last saved report · {i.report.provider} · {i.report.at} · {i.report.summary}</p>}
      {i.others.length>0&&<p>Shared value · {i.confidence} confidence · {i.others.map(c=>report?c.name+' · ':<a key={c.id} href={'#/investigations/'+c.id}>{c.name} → </a>)}</p>}
    </section>)}
    {data.more&&<p>Showing 100 leads. See the complete inventory for more.</p>}
    {data.progress.map(p=><section key={p.name} className="entry">
      <strong>{p.name} · {p.steps.filter(Boolean).length}/{p.steps.length} steps · {p.actor} · {p.stamp}</strong>
      <p>{p.findings||'No playbook findings.'}</p>
    </section>)}
  </>
}

export function CaseWorkflow({ id }: {id:string}) {
  const [name,select]=useState('Phishing')
  const [version,refresh]=useState(0)
  const path='cases/'+id+'/workflow'
  const {data,error}=useRecord<Workflow & {guides:Record<string,string[]>}>(path+'?v='+version)
  const {run,saving,notice}=useSave()
  if(!data) return error?<Notice error>{error}</Notice>:<p>Loading procedures…</p>
  const [objective,required,extra,...steps]=data.guides[name]
  steps.push('Document sources, limitations, conclusions and recommendations in the case report.')
  const previous=data.progress.find(p=>p.name===name)
  return <div className="pair">
    <section className="panel block"><h2>Investigation playbook</h2>
      <label>Procedure<select value={name} onChange={e=>select(e.target.value)}>
        {Object.keys(data.guides).map(k=><option key={k}>{k}</option>)}</select></label>
      <p>{objective}</p><p>Required · {required}<br/>Optional · {extra}</p>
      <div className="actions"><a href={'#/forensics/'+id}>Forensics</a><a href="#/intelligence">Intelligence</a><a href={'#/reports/'+id}>Report</a></div>
      <form key={name+(previous?.revision??0)} className="guide-steps" onSubmit={e=>{
        e.preventDefault()
        const values=new FormData(e.currentTarget)
        void run(async()=>{
          await request(path,json('PUT',{name,revision:previous?.revision??0,
            steps:steps.map((_,i)=>values.has(String(i))),findings:values.get('findings')}))
          refresh(version+1)
        })
      }}>
        {steps.map((s,i)=><label className="check" key={i}><input name={String(i)} type="checkbox" defaultChecked={previous?.steps[i]}/>{i+1}. {s}</label>)}
        <label>Playbook findings<textarea name="findings" rows={4} maxLength={4000} defaultValue={previous?.findings}/></label>
        <button className="btn primary" disabled={saving}>Save progress</button>{notice}
      </form>
    </section>
    <section className="panel block case-leads"><Leads data={data}/></section>
  </div>
}
