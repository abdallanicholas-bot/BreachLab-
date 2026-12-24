import { useState } from 'react'
import { Copy, Plus, Save, Unplug } from 'lucide-react'
import { request, json } from '../api.ts'
import { Heading, Notice } from '../ui.tsx'
import { useRecord, useSave } from '../shared.tsx'
import type { ViewProps } from '../records.ts'
import { Exercises } from './Exercises.tsx'
import { Canvas } from './Canvas.tsx'
import { device, devices, services, starter, type Device, type Lab, type Kind } from './model.ts'
import './range.css'

function Editor({ id, initial, onSave, workspace }: ViewProps & { id: string; initial: Lab }) {
  const [lab, setLab] = useState(initial)
  const [dirty, setDirty] = useState(!id)
  const { nodes, edges } = lab.topology
  const [selected, choose] = useState(nodes[0]?.id ?? '')
  const [kind, setKind] = useState<Kind>('Workstation')
  const [peer, connect] = useState('')
  const { run, saving, notice } = useSave()
  const node = nodes.find(n => n.id === selected)
  function change(patch: Partial<Lab>) { setLab({ ...lab, ...patch }); setDirty(true) }
  function update(n: Device) { change({ topology: { nodes: nodes.map(old => n.id === old.id ? n : old), edges } }) }
  function select(key: string) { choose(key); connect('') }
  function unlink(index: number) { change({ topology: { nodes, edges: edges.filter((_, i) => i !== index) } }) }
  const neighbors = edges.filter(e => [e.a, e.b].includes(selected))
  const available = nodes.filter(n => n.id !== selected && !neighbors.some(e => [e.a, e.b].includes(n.id)))
  async function save(copy: boolean) {
    const create = !id || copy
    const payload = { name: copy ? lab.name.slice(0, 92) + ' · copy' : lab.name, topology: lab.topology, revision: lab.revision }
    const result = await request<{ id: string; revision: number }>(create ? 'labs' : 'labs/' + id, json(create ? 'POST' : 'PUT', payload))
    setLab({ ...payload, revision: result.revision })
    setDirty(false)
    await onSave('Lab saved.', 'range/' + result.id)
  }
  return <>
    <section className="panel lab">
      <div className="tools">
        <input aria-label="Lab name" value={lab.name} maxLength={100} onChange={e => change({ name: e.target.value })} />
        {id && <button className="btn" disabled={saving} onClick={() => void run(() => save(true))}><Copy size={15}/>Save copy</button>}
        <button className="btn primary" disabled={saving || !dirty} onClick={() => void run(() => save(false))}><Save size={15}/>{dirty ? 'Save lab' : 'Saved'}</button>
      </div>
      {notice}
      <div className="lab-grid">
        <div>
          <div className="tools">
            <select aria-label="Device type" value={kind} onChange={e => setKind(e.target.value as Kind)}>
              {devices.map(d => <option key={d}>{d}</option>)}
            </select>
            <button className="btn" disabled={nodes.length >= 32} onClick={() => {
              const next = device(kind, nodes)
              change({ topology: { nodes: [...nodes, next], edges } })
              select(next.id)
            }}><Plus size={16}/>Add device</button>
            <span className="label">{nodes.length} nodes · {edges.length} links</span>
          </div>
          <Canvas graph={lab.topology} selected={selected} change={update} choose={select} unlink={unlink}/>
          <p>Drag or use arrow keys to move. Press Enter or Space to select. Select a device to edit its settings, or select a line to disconnect it. Save changes before leaving.</p>
        </div>
        {node ? <div className="config">
          <h3>{node.kind}</h3>
          <label>Device name<input maxLength={40} value={node.name} onChange={e => update({ ...node, name: e.target.value })}/></label>
          <label>IPv4 / prefix<input value={node.address} onChange={e => update({ ...node, address: e.target.value })}/></label>
          <label>Segment<input value={node.segment} onChange={e => update({ ...node, segment: e.target.value })}/></label>
          <label>Operating system<select value={node.os} onChange={e => update({ ...node, os: e.target.value })}>
            <option>Windows</option><option>Linux</option><option>Appliance</option></select></label>
          {node.kind === 'Firewall' && <label>Firewall policy<select value={node.policy} onChange={e => update({ ...node, policy: e.target.value })}>
            <option>Allow</option><option>Block crossing</option><option>Block all</option></select></label>}
          {node.kind === 'Firewall' && <>
            <span className="label">Deny services</span>
            <div className="service-grid">{services.map(s=><label key={s} className="check">
              <input type="checkbox" checked={node.blocked?.includes(s)??false} onChange={e=>update({...node,
                blocked:e.target.checked?[...(node.blocked??[]),s]:(node.blocked??[]).filter(v=>v!==s)})}/>Block {s}</label>)}</div>
          </>}
          <span className="label">Services</span>
          <div className="service-grid">{services.map(s => <label className="check" key={s}>
            <input type="checkbox" checked={node.services.includes(s)} onChange={e => update({ ...node,
              services: e.target.checked ? [...node.services, s] : node.services.filter(v => v !== s) })}/>{s}</label>)}</div>
          <label className="check"><input type="checkbox" checked={node.hardened} onChange={e => update({ ...node, hardened: e.target.checked })}/>Harden access</label>
          <label className="check"><input type="checkbox" checked={node.isolated} onChange={e => update({ ...node, isolated: e.target.checked })}/>Isolate device</label>
          <label>Connect to<select value={peer} onChange={e => connect(e.target.value)}>
            <option value="">Choose device</option>{available.map(n => <option key={n.id} value={n.id}>{n.name}</option>)}
          </select></label>
          <button className="btn" disabled={!peer || edges.length >= 80} onClick={() => {
            change({ topology: { nodes, edges: [...edges, { a: selected, b: peer }] } })
            connect('')
          }}>Connect devices</button>
          <button className="remove" onClick={() => {
            const rest = nodes.filter(n => n.id !== selected)
            change({ topology: { nodes: rest, edges: edges.filter(e => !neighbors.includes(e)) } })
            select(rest[0]?.id ?? '')
          }}><Unplug size={15}/>Remove device</button>
        </div> : <div className="empty"><p>Add a device to begin.</p></div>}
      </div>
    </section>
    {id ? <Exercises nodes={nodes} id={id} revision={lab.revision} dirty={dirty} workspace={workspace} onSave={onSave} /> :
      <div className="panel block exercises"><h2>Defensive exercises</h2><p>Save this lab to practice containment, identity controls and segmentation.</p></div>}
  </>
}

export function Range({ id, ...props }: ViewProps & { id: string }) {
  const { data, error } = useRecord<Lab>(id ? 'labs/' + id : null)
  const [initial] = useState(starter)
  return <>
    <Heading title="Cyber Range" description="Simulated topology · No virtual machines or live network traffic">
      <div className="actions">
        <select aria-label="Open lab" value={id} onChange={e => { location.hash = '#/range/' + e.target.value }}>
          <option value="">New lab</option>{props.workspace.labs.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}
        </select>
      </div>
    </Heading>
    {error && <Notice error>{error}</Notice>}
    {(!id || data) && <Editor id={id} initial={data ?? initial} {...props} />}
  </>
}
