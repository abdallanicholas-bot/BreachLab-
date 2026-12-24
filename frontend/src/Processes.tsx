import type { EventRow } from './Timeline.tsx'
import { useRecord } from './shared.tsx'
import { Notice } from './ui.tsx'

export function Processes({ id,pick }: {id:string;pick:(key:number)=>void}) {
  const {data,error}=useRecord<{rows:EventRow[];more:boolean}>('cases/'+id+'/processes')
  if(error) return <Notice error>{error}</Notice>
  if(!data) return <p>Building process tree…</p>
  const rows=data.rows
  const same=(a:EventRow,b:EventRow)=>a.host===b.host && (!!a.host || a.evidence_id===b.evidence_id)
  const processes=rows.filter(r=>r.category==='Process'||!rows.some(p=>p.category==='Process'&&p.pid===r.pid&&same(p,r)))
  const seen=new Set<number>()
  function branch(r:EventRow, depth=0):React.ReactNode {
    if(seen.has(r.id)||depth>16) return null
    seen.add(r.id)
    const children=processes.filter(c=>same(r,c)&&c.parent===r.pid&&c.id!==r.id)
    const activity=rows.filter(n=>n.pid===r.pid&&same(r,n)&&n.id!==r.id)
    const details=JSON.parse(r.fields)
    return <li key={r.id}><details open={depth<2}><summary>{r.host} · PID {r.pid} · {details.process || r.description.slice(0,65)}</summary>
      <p>{r.stamp||'Time unknown'} · {r.actor||'Unknown user'} · Parent {r.parent||'unknown'}</p>
      {children.some(c=>c.stamp&&r.stamp&&c.stamp<r.stamp)&&<Notice>Reported child predates its parent. Review clock offsets and ID reuse.</Notice>}
      <button className="entity" onClick={()=>pick(r.id)}>Event {r.id} · {r.source} →</button>
      {activity.slice(0,12).map(e=><div key={e.id}><button className="entity" onClick={()=>pick(e.id)}>{e.category} · {e.description.slice(0,90)}</button></div>)}
      {!!children.length&&<ul>{children.map(c=>branch(c,depth+1))}</ul>}
    </details></li>
  }
  return <div className="block">
    <p>Across this case, grouped by reported host and process IDs. Parent links and associated activity are leads. IDs may be reused. {data.more&&'Limited to the first 500 records with IDs.'}</p>
    {!processes.length && <p>No process identifiers recorded.</p>}
    <ul className="processes">{processes.filter(r=>!processes.some(p=>same(p,r)&&p.pid===r.parent)).map(r=>branch(r))}{processes.map(r=>branch(r))}</ul>
  </div>
}

export function Signals({id,pick}:{id:string;pick:(n:number)=>void}){
  const {data,error}=useRecord<{rows:{id:number;actor:string;host:string;name:string;times:number;stamp:string}[]}>('cases/'+id+'/accounts/activity')
  return <>{error&&<Notice error>{error}</Notice>}{!!data?.rows.length&&<Notice>
    <p>Repeated failures in ten minutes · Low confidence. Verify the source and user context.</p>
    {data.rows.map(r=><button className="event" key={r.id} onClick={()=>pick(r.id)}>{r.actor} · {r.host} · {r.times} failures · {r.name} · {r.stamp}</button>)}
  </Notice>}</>
}
