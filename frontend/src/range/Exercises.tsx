import { useState } from 'react'
import { Play } from 'lucide-react'
import { json, request } from '../api.ts'
import { useRecord, useSave } from '../shared.tsx'
import { Notice } from '../ui.tsx'
import { formatTime, type ViewProps } from '../records.ts'

const lessons = {
  Containment: ['Beginner', 'A workstation reports unusual activity after opening a training email. Contain the device.', 'Select the first workstation and turn on isolation.'],
  Identity: ['Intermediate', 'Reject weak sign-ins while keeping the server’s Identity service available.', 'Keep the first server reachable. Enable Identity and harden its access policy.'],
  Segmentation: ['Advanced', 'Deny communication to the first server without isolating devices or deleting links.', 'Use different segments and set every boundary firewall to Block crossing. Check for alternate paths.'],
}
export interface Run {
  id: string; scenario: string; revision: number; started_at: string
  result: { completed: boolean; explanation: string; workstation: string; server: string; permitted: boolean
    events: { timestamp: string; category: string; description: string; host: string }[] }
}

export function Exercises({ id, revision, dirty, workspace, onSave }: ViewProps & { id: string; revision: number; dirty: boolean }) {
  const [scenario, choose] = useState<keyof typeof lessons>('Containment')
  const [target, setTarget] = useState('new')
  const [selected, pick] = useState('')
  const [version, bump] = useState(0)
  const path = 'labs/' + id + '/runs'
  const { data, error } = useRecord<{runs: Run[]}>(path + '?v=' + version)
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
        <details key={scenario}><summary>Show hint</summary><p>{hint}</p></details>
        {dirty && <p>Save your topology to test these changes.</p>}
        <button className="btn primary" disabled={dirty || saving} onClick={() => void run(async () => {
          const result = await request<{id:string}>(path, json('POST', { scenario, revision }))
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
