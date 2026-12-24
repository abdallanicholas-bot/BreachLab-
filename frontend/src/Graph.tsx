import { useState } from 'react'
import { Connections, type Node } from './Connections.tsx'
import { useRecord } from './shared.tsx'
import { Notice } from './ui.tsx'

export function Graph({ id, open, evidence }: {id:string;open:(key:number)=>void;evidence:(key:string)=>void}) {
  const [focus,set]=useState({key:'c',label:'Investigation'})
  const [kind,filter]=useState('')
  const [q,search]=useState('')
  const [offset,page]=useState(0)
  const params=new URLSearchParams({node:focus.key,kind,q,offset:String(offset)})
  const {data,error}=useRecord<{rows:(Node & {source:string})[];more:boolean}>('cases/'+id+'/graph?'+params)
  function pick(n:{key:string;label:string}) { set(n);filter('');search('');page(0) }
  return <section className="panel block">
    <div className="actions">
      <h2>Investigation graph</h2>
      <button className="btn" onClick={()=>pick({key:'c',label:'Investigation'})}>Center case</button>
      {focus.key.startsWith('v') && <button className="btn" onClick={()=>open(Number(focus.key.slice(1)))}>Open in timeline</button>}
      {focus.key.startsWith('e') && <button className="btn" onClick={()=>evidence(focus.key.slice(1))}>Inspect evidence</button>}
      {focus.key.startsWith('i') && <a href={'#/intelligence/'+focus.key.slice(1)}>Global history →</a>}
    </div>
    <p>Choose a node to expand its links. Search spans this case. Edges show recorded associations, without implying causation.</p>
    <div className="filters">
      <label>Search case nodes<input type="search" value={q} maxLength={200} onChange={e=>{search(e.target.value);page(0)}}/></label>
      <label>Node type<select value={kind} onChange={e=>{filter(e.target.value);page(0)}}>
        <option value="">All types</option>
        {['Case','Evidence','Event','User','Process','File','Hash','IP','Domain','Email','URL','Certificate'].map(k=><option key={k}>{k}</option>)}
      </select></label>
    </div>
    <h3>{q ? 'Search results' : focus.label}</h3>
    {error?<Notice error>{error}</Notice>:!data?<p>Loading connections…</p>:<div className="pair">
      <div><Connections center={q?'Case search':focus.label} rows={data.rows} pick={pick}/><p>First eight visible edges. All results are listed.</p></div>
      <div className="chronology">{data.rows.map((n,i)=><div className="entry" key={i}>
        <button className="entity" onClick={()=>pick(n)}>{n.kind} · {n.label}</button><p>{n.reason}</p>
        {n.source && <button className="entity" onClick={()=>evidence(n.source)}>Evidence · {n.source.slice(0,8)} →</button>}
      </div>)}</div>
    </div>}
    {(offset>0 || data?.more) && <div className="actions"><button disabled={!offset} onClick={()=>page(offset-80)}>Previous</button>
      <button disabled={!data?.more} onClick={()=>page(offset+80)}>Next</button></div>}
  </section>
}
