import { useState } from 'react'
import { type Device, services } from './model.ts'
import { Play } from 'lucide-react'
import { json, request } from '../api.ts'
import { useRecord, useSave } from '../shared.tsx'
import { Notice } from '../ui.tsx'
import { formatTime, type ViewProps } from '../records.ts'

interface Goal {
  description?:string; objective?:string; difficulty?:string; hint?:string; events?:string[]; expected?:string
  title: string; source: string; target: string; service: string; allow: boolean; require_hardening: boolean
}
const lessons = {
  'Web incident': ['Intermediate','A web worker reported an unusual file change. Contain the affected server and harden access.','Select the first server and enable isolation and access hardening.'],
  'Suspicious sign-ins': ['Intermediate','Investigate repeated sign-in failures and improve the verification policy without losing Identity service.','Harden the server and keep Identity reachable.'],
  'Phishing incident': ['Beginner','Review a reported email, a browser download and workstation activity. Contain the affected workstation.','Isolate the first workstation, then investigate the evidence.'],
  Custom: ['Custom', 'Choose an endpoint pair and the service policy you want to test.', 'Make sure both endpoints exist and are physically linked. Availability requires a permitted path and the service enabled.'],
  Containment: ['Beginner', 'A workstation reports unusual activity after opening a training email. Contain the device.', 'Select the first workstation and turn on isolation.'],
  Identity: ['Intermediate', 'Reject weak sign-ins while keeping the server’s Identity service available.', 'Keep the first server reachable. Enable Identity and harden its access policy.'],
  Segmentation: ['Advanced', 'Deny communication to the first server without isolating devices or deleting links.', 'Use different segments and set every boundary firewall to Block crossing. Check for alternate paths.'],
}
export interface Run {
  id: string; scenario: string; revision: number; started_at: string
  result: { goal?: Goal; completed: boolean; explanation: string; workstation: string; server: string; permitted: boolean
    events: { timestamp: string; category: string; description: string; host: string }[] }
}

export function Exercises({ nodes, id, revision, dirty, workspace, onSave }: ViewProps & { nodes: Device[]; id: string; revision: number; dirty: boolean }) {
  const [scenario, choose] = useState<keyof typeof lessons>('Containment')
  const [goal, setGoal] = useState<Goal>({ title: 'Protected file access', source: '', target: '', service: 'Files', allow: true, require_hardening: true })
  const [target, setTarget] = useState('new')
  const [selected, pick] = useState('')
  const [version, bump] = useState(0)
  const path = 'labs/' + id + '/runs'
  const { data, error } = useRecord<{runs: Run[]}>(path + '?v=' + version)
  const library='labs/'+id+'/scenarios'
  const saved=useRecord<{id:string;stamp:string;revision:number;goal:Goal}[]>(library+'?v='+version)
  const [template,select]=useState('')
  const chosen=saved.data?.find(s=>s.id===template)??saved.data?.[0]
  const { run, saving, notice } = useSave()
  const current = data?.runs.find(r => r.id === selected) ?? data?.runs[0]
  const [level, objective, hint] = lessons[scenario]
  return <section className="panel block exercises">
    <h2>Defensive exercises</h2>
    <div className="pair">
      <div className="lesson">
        <label>Exercise<select value={scenario} onChange={e => choose(e.target.value as keyof typeof lessons)}>
          {Object.keys(lessons).map(name => <option key={name}>{name}</option>)}
        </select></label>
        <span className="label">{level} · Simulated</span><p>{objective}</p>
        {scenario === 'Custom' && <>
          {saved.error&&<Notice error>{saved.error}</Notice>}
          {chosen && <>
            <label>Saved scenarios<select value={chosen.id} onChange={e=>select(e.target.value)}>
              {saved.data?.map(t=><option value={t.id} key={t.id}>{t.goal.title} · v{t.revision} · {t.stamp}</option>)}
            </select></label>
            <div className="actions">
              <button className="btn" onClick={()=>setGoal(chosen.goal)}>Load for editing</button>
              <button className="btn" disabled={saving} onClick={()=>void run(async()=>{
                const r=await request<{id:string}>(library+'/'+chosen.id+'/replay',{method:'POST'})
                pick(r.id);bump(version+1)
                await onSave('Replayed the saved network snapshot.')
              })}>Replay saved network</button>
            </div>
          </>}
          <label>Exercise title<input maxLength={80} value={goal.title} onChange={e => setGoal({ ...goal, title: e.target.value })}/></label>
          <label>Difficulty<select value={goal.difficulty??'Intermediate'} onChange={e=>setGoal({...goal,difficulty:e.target.value})}>
            {['Beginner','Intermediate','Advanced'].map(k=><option key={k}>{k}</option>)}</select></label>
          {(['description','objective','expected','hint'] as const).map(field=>
            <label key={field}>{({description:'Scenario description',objective:'Learning objective',expected:'Expected findings',hint:'Scenario hint'})[field]}
              <input maxLength={400} value={goal[field]??''} onChange={e=>setGoal({...goal,[field]:e.target.value})}/></label>)}
          <label>Additional synthetic observations<textarea placeholder="Up to eight lines, 180 characters each" rows={3}
            value={(goal.events??[]).join('\n')} onChange={e=>setGoal({...goal,events:e.target.value?e.target.value.split('\n'):[]})}/></label>
          {(['source', 'target'] as const).map(field => <label key={field}>{field === 'source' ? 'Workstation' : 'Server'}
            <select value={goal[field]} onChange={e => setGoal({ ...goal, [field]: e.target.value })}>
              <option value="">Select device</option>
              {nodes.filter(n => n.kind === (field === 'source' ? 'Workstation' : 'Server')).map(n =>
                <option key={n.id} value={n.id}>{n.name}</option>)}
            </select>
          </label>)}
          <label>Required service<select value={goal.service} onChange={e => setGoal({ ...goal, service: e.target.value })}>
            {services.map(s => <option key={s}>{s}</option>)}</select></label>
          <label className="check"><input type="checkbox" checked={goal.allow} onChange={e => setGoal({ ...goal, allow: e.target.checked })}/>Require availability (uncheck to deny)</label>
          <label className="check"><input type="checkbox" checked={goal.require_hardening} onChange={e => setGoal({ ...goal, require_hardening: e.target.checked })}/>Require server hardening</label>
          <p>Save an immutable version with this network. Run exercise tests your current saved topology. Replay repeats the original settings and event times.</p>
          <button className="btn" disabled={dirty||saving||!goal.title.trim()||!goal.source||!goal.target} onClick={()=>void run(async()=>{
            const r=await request<{id:string}>(library,json('POST',{revision,scenario,goal}))
            select(r.id);bump(version+1);await onSave('Scenario version saved.')
          })}>Save scenario version</button>
        </>}
        <details key={scenario}><summary>Show hint</summary><p>{scenario==='Custom'&&goal.hint?goal.hint:hint}</p></details>
        {dirty && <p>Save your topology to test these changes.</p>}
        <button className="btn primary" disabled={dirty || saving || (scenario === 'Custom' && (!goal.title.trim() || !goal.source || !goal.target))} onClick={() => void run(async () => {
          const result = await request<{id:string}>(path, json('POST', { scenario, revision, goal: scenario === 'Custom' ? goal : null }))
          pick(result.id)
          bump(version + 1)
          await onSave('Exercise recorded.')
        })}><Play size={15}/>Run exercise</button>
        {notice}{error && <Notice error>{error}</Notice>}
      </div>
      {current ? <div className="lesson">
        <label>Run history<select value={current.id} onChange={e => pick(e.target.value)}>
          {data?.runs.map(row => <option key={row.id} value={row.id}>{row.scenario} · v{row.revision} · {formatTime(row.started_at, workspace.preferences)} · {row.result.completed ? 'Complete' : 'Review'}</option>)}
        </select></label>
        <span className={'tag ' + (current.result.completed ? 'mint' : 'gold')}>{current.result.completed ? 'Objective complete' : 'Changes needed'}</span>
        <p>{current.result.workstation} → {current.result.server} · {current.result.permitted ? 'Path allowed' : 'Path blocked'}</p>
        {current.result.events.map((event, i) => <div className="entry" key={i}>
          <strong>{event.timestamp.slice(11,19)} UTC · {event.category}</strong><p>{event.host} · {event.description}</p>
        </div>)}
        <p>{current.result.explanation}</p>
        {current.result.goal?.expected&&<p>Expected findings · {current.result.goal.expected}</p>}
        {current.result.goal && <button className="btn" onClick={() => {
          choose('Custom')
          setGoal(current.result.goal!)
        }}>Load this goal</button>}
        <label>File this run in<select value={target} onChange={e => setTarget(e.target.value)}>
          <option value="new">A new training case</option>
          {workspace.cases.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select></label>
        <button className="btn" disabled={saving} onClick={() => void run(async () => {
          const out = await request<{case_id:string}>('runs/' + current.id + '/cases/' + target, { method: 'POST' })
          await onSave('Simulation evidence linked and indexed.', 'forensics/' + out.case_id)
        })}>Investigate run</button>
      </div> : <p>Run a baseline, edit the saved network, then repeat to compare results.</p>}
    </div>
  </section>
}
