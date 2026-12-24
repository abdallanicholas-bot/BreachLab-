export type Node = { key:string; kind:string; label:string; reason:string }
export function Connections({ center, rows, pick }: { center:string; rows:Node[]; pick:(n:Node)=>void }) {
  if (!rows.length) return <p>No matching relationships.</p>
  const shown=rows.slice(0,8)
  const height=shown.length*58
  return <svg role="group" aria-label="Related records" viewBox={'0 0 510 '+height} width="100%" className="network-map">
    {shown.map((_,i) => <path key={i} d={'M160 '+height/2+' C220 '+height/2+' 195 '+(29+i*58)+' 240 '+(29+i*58)} stroke="#477c82" fill="none"/>)}
    <rect width="169" height="44" y={height/2-22} rx="9" fill="#123a36" stroke="#53ddc3"/>
    <text x="84" y={height/2+4} fill="#a3f6e6" fontSize="12" textAnchor="middle">{center.slice(0,22)}</text>
    {shown.map((n,i) => <g role="button" key={i} tabIndex={0} transform={'translate(240 '+(i*58+4)+')'}
      className="graph-point" aria-label={'Explore '+n.kind+' '+n.label} onClick={() => pick(n)}
      onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();pick(n)}}}>
      <title>{n.label+' · '+n.reason}</title><rect width="268" height="50" rx="8" stroke="#39536a" fill="#172432"/>
      <text x="12" y="19" fill="#e9f5ff" fontSize="13">{n.label.slice(0,34)}</text>
      <text x="12" y="37" fill="#98b8d2" fontSize="11">{n.kind} · {n.reason.slice(0,28)}</text>
    </g>)}
  </svg>
}
