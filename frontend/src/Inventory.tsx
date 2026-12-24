import { Attach } from './Workflow.tsx'
import { useState } from 'react'
import { json, request } from './api.ts'
import { useRecord, useSave } from './shared.tsx'
import { Notice } from './ui.tsx'
import { Connections } from './Connections.tsx'
import type { ViewProps } from './records.ts'
import { Assessment, Providers, type Result } from './Intelligence.tsx'

const kinds = ['Domain','IP','URL','Hash','Email','File','Process','Certificate','User']
const severities = ['Informational','Low','Medium','High','Critical']
export type Indicator = { id:number; kind:string; value:string; severity:string; first_seen:string; last_seen:string; sources:string; observations:number
  label:string; revision:number; match:boolean; cases:{id:string;name:string}[] }
type Detail = Indicator & {
  history:Result[]; notes:{actor:string;stamp:string;severity:string;label:string;note:string}[]
  sightings:{name:string;source:string;evidence:string;case_id:string;investigation:string;observed:string;detail:string;actor:string}[]
  related:{id:number;value:string;kind:string;reason:string}[]
}

export function SaveIndicator({ kind, value, related }: Pick<Result,'kind'|'value'|'related'>) {
  const { run, saving, notice } = useSave()
  return <div><button className="btn" disabled={saving} onClick={() => void run(async () => {
    const r = await request<{ id:number }>('indicators',json('POST',{kind,value,related}))
    location.hash='#/intelligence/'+r.id
  })}>Save to inventory</button>{notice}</div>
}

export function Inventory() {
  const [q,search]=useState('')
  const [filters,update]=useState({kind:'',severity:'',source:''})
  const [offset,page]=useState(0)
  const params=new URLSearchParams({q,...filters,offset:String(offset)})
  const {data,error}=useRecord<{rows:Indicator[];more:boolean}>('indicators?'+params)
  const { run, saving, notice } = useSave()
  return <>
    <section className="panel block">
      <details><summary>Add an indicator</summary><form className="tools" onSubmit={e=>{
        e.preventDefault()
        const body=Object.fromEntries(new FormData(e.currentTarget))
        void run(async()=>{
          const r=await request<{id:number}>('indicators',json('POST',body))
          location.hash='#/intelligence/'+r.id
        })
      }}>
        <select name="kind" aria-label="New type">{kinds.map(k=><option key={k}>{k}</option>)}</select>
        <input required name="value" aria-label="New value" placeholder="Indicator value" autoComplete="off"/>
        <button className="btn" disabled={saving}>Record indicator</button>
      </form>{notice}</details>
      <div className="filters">
        <label>Find indicator<input type="search" value={q} onChange={e=>{search(e.target.value);page(0)}} placeholder="Value or classification"/></label>
        {(['kind','severity','source'] as const).map(k=><label key={k}>{k==='kind'?'Type':k==='severity'?'Severity':'Source'}
          <select value={filters[k]} onChange={e=>{update({...filters,[k]:e.target.value});page(0)}}>
            <option value="">All</option>
            {(k==='kind'?kinds:k==='severity'?severities:['Email','Timeline','Evidence','Simulation','Manual','VirusTotal','AbuseIPDB']).map(v=><option key={v}>{v}</option>)}
          </select>
        </label>)}
      </div>
    </section>
    <section className="panel block">
      {error ? <Notice error>{error}</Notice> : !data ? <p>Reading inventory…</p> : !data.rows.length ? <p>No matching indicators. Save a local result, import evidence or change the filters.</p> :
        data.rows.map(r=><div className="indicator-row" key={r.id}>
          <div><span className="label">{r.kind} · {r.severity} {r.match && ' · Offline list match'}</span>
            <h3><a href={'#/intelligence/'+r.id}>{r.value}</a></h3><p>{r.label} · {r.sources} · {r.observations} observations</p></div>
          <div><p>First seen {r.first_seen.slice(0,10)} · Last seen {r.last_seen.slice(0,10)}</p>
            {r.cases.map(c=><a key={c.id} href={'#/investigations/'+c.id}>{c.name} → </a>)}</div>
        </div>)}
      {(offset>0||data?.more) && <div className="actions"><button disabled={!offset} onClick={()=>page(offset-40)}>Previous</button>
        <span>Page {1+offset/40}</span><button disabled={!data?.more} onClick={()=>page(offset+40)}>Next</button></div>}
    </section>
  </>
}

export function IndicatorView({ id,...props }:ViewProps & {id:string}) {
  const [version,bump]=useState(0)
  const { data:r,error }=useRecord<Detail>('indicators/'+id+'?v='+version)
  const { run, saving,notice }=useSave()
  if(!r) return error?<Notice error>{error}</Notice>:<p>Opening indicator…</p>
  return <>
    <section className="panel block">
      <div className="actions"><span className="tag mint">{r.kind}</span><span>{r.severity} · {r.label || 'Unclassified'}</span></div>
      <h2 className="mono">{r.value}</h2><p>First seen {r.first_seen} · Last seen {r.last_seen} · {r.observations} observations</p>
      <div className="actions">{r.cases.map(c=><a key={c.id} href={'#/investigations/'+c.id}>{c.name} →</a>)}</div>
      <Attach {...props} kind={r.kind} value={r.value} context={r.label}/>
      {r.match && <Notice>Exact match on the local watchlist. Verify the source before drawing conclusions.</Notice>}
    </section>
    <div className="pair">
      <div>
        <section className="panel block"><h2>Relationships</h2><p>Shared evidence suggests a lead. It cannot establish causation.</p>
          <Connections center={r.value} rows={r.related.map(n=>({key:String(n.id),kind:n.kind,label:n.value,reason:n.reason}))}
            pick={n=>{location.hash='#/intelligence/'+n.key}}/>
          {r.related.map((n,i)=><p key={i}><a href={'#/intelligence/'+n.id}>{n.value}</a> · {n.reason}</p>)}
        </section>
        <section className="panel block"><h2>Recent observations</h2><p>Up to 100 source and case links.</p>
          {r.sightings.map((s,i)=><div key={i} className="entry"><strong>{s.name || s.source}</strong><p>{s.observed} · {s.source} · {s.detail} · {s.actor}</p>
            {s.case_id && <a href={'#/forensics/'+s.case_id}>{s.investigation} →</a>} <code>{s.evidence}</code></div>)}
        </section>
      </div>
      <div>
        <form className="panel block" key={r.revision} onSubmit={e=>{
          e.preventDefault()
          const body=Object.fromEntries(new FormData(e.currentTarget))
          void run(async()=>{await request('indicators/'+id,json('PUT',{...body,revision:r.revision}));bump(version+1)})
        }}>
          <h2>Analyst review</h2>
          <label>Classification<input name="label" maxLength={80} defaultValue={r.label}/></label>
          <label>Severity<select name="severity" defaultValue={r.severity}>{severities.map(s=><option key={s}>{s}</option>)}</select></label>
          <label>Analyst observation<textarea name="note" maxLength={2000}/></label>
          <button className="btn primary" disabled={saving}>Save review</button>{notice}
          {r.notes.map((n,i)=><div key={i} className="entry">{n.actor} · {n.stamp}<p>{n.severity} · {n.label} · {n.note}</p></div>)}
        </form>
        <Providers {...props} result={{value:r.value,kind:r.kind,source:'Inventory',facts:{},findings:[],timestamp:r.last_seen}}/>
        <section className="panel block"><h2>Reputation history</h2>
          {!r.history.length && <p>No saved provider reports.</p>}
          {r.history.map((h,i)=><Assessment key={i} result={{...h,source:'History'}}/>)}
        </section>
      </div>
    </div>
  </>
}
