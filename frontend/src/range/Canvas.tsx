import { useRef } from 'react'
import { BrickWall, Cable, Laptop, Router, Server } from 'lucide-react'
import type { Device, Topology } from './model.ts'

const icons = { Workstation: Laptop, Server, Switch: Cable, Router, Firewall: BrickWall }

export function Canvas({ graph, selected, change, choose, unlink }: {
  graph: Topology; selected: string; change: (node: Device) => void; choose: (key: string) => void; unlink: (index: number) => void
}) {
  const drag = useRef<{ node: Device; x: number; y: number } | null>(null)
  return <div className="canvas"><svg viewBox="0 0 1000 500" aria-label="Simulated topology"
    onPointerMove={e => {
      const state = drag.current
      if (!state) return
      const scale = 1000 / e.currentTarget.getBoundingClientRect().width
      change({ ...state.node,
        x: Math.round(Math.max(78, Math.min(922, state.node.x + (e.clientX - state.x) * scale))),
        y: Math.round(Math.max(50, Math.min(450, state.node.y + (e.clientY - state.y) * scale))) })
    }} onPointerUp={() => { drag.current = null }} onPointerCancel={() => { drag.current = null }}>
    <defs><pattern id="dots" width="25" height="25" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="1.3" fill="#2c3b4e"/></pattern></defs>
    <rect width="1000" height="500" fill="url(#dots)"/>
    {graph.edges.map((edge, i) => {
      const a = graph.nodes.find(n => n.id === edge.a)!
      const b = graph.nodes.find(n => n.id === edge.b)!
      return <g className="wire" key={i} role="button" tabIndex={0} aria-label={'Disconnect ' + a.name + ' and ' + b.name}
        onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); unlink(i) } }} onClick={() => unlink(i)}>
        <title>Click to disconnect {a.name} and {b.name}</title>
        <path d={'M' + a.x + ',' + a.y + 'L' + b.x + ',' + b.y} stroke={a.isolated || b.isolated ? '#c7866a' : '#51bead'} />
        <path d={'M' + a.x + ',' + a.y + 'L' + b.x + ',' + b.y} stroke="transparent" className="hit"/>
      </g>
    })}
    {graph.nodes.map(n => {
      const Icon = icons[n.kind]
      return <g role="button" tabIndex={0} aria-label={n.name} className="device" key={n.id}
        transform={'translate(' + n.x + ' ' + n.y + ')'} onKeyDown={e => {
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(n.id); return }
          const dx = Number(e.key === 'ArrowRight') - Number(e.key === 'ArrowLeft')
          const dy = Number(e.key === 'ArrowDown') - Number(e.key === 'ArrowUp')
          if (!dx && !dy) return
          e.preventDefault()
          change({ ...n, x: Math.max(78, Math.min(922, n.x + dx * 10)), y: Math.max(50, Math.min(450, n.y + dy * 10)) })
        }}
        onPointerDown={e => {
          e.currentTarget.setPointerCapture(e.pointerId)
          drag.current = { node: n, x: e.clientX, y: e.clientY }
          choose(n.id)
        }}>
        <rect x="-76" y="-46" rx="11" width="152" height="92" fill={selected === n.id ? '#153a39' : '#172233'}
          stroke={selected === n.id ? '#53ddc3' : '#3b5067'}/>
        <Icon x="-13" y="-36" size={26} color={n.isolated ? '#ff9089' : '#75e3d0'} />
        <text textAnchor="middle" y="10" fill="#f0f5fb" fontSize="15">{n.name.slice(0, 15)}</text>
        <text textAnchor="middle" y="30" fill="#a4bad0" fontSize="12">{n.isolated ? 'Isolated' : n.address.slice(0, 19)}</text>
      </g>
    })}
  </svg></div>
}
