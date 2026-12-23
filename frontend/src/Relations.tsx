interface Point { id: number; category: string; reason: string; source: string; description: string }
export function Relations({ center, rows, pick }: { center: number; rows: Point[]; pick: (id: number) => void }) {
  if (!rows.length) return null
  const sample = rows.slice(0, 6)
  const h = sample.length * 55 + 10
  return <div>
    <svg role="group" aria-label="Potential event relationships" viewBox={'0 0 340 ' + h} width="100%">
      {sample.map((r, i) => <path key={r.id} d={'M64 ' + h / 2 + ' Q115 ' + (32 + i * 55) + ' 140 ' + (32 + i * 55)}
        stroke="#498b87" strokeDasharray="4 3" fill="none"/>)}
      <rect x="2" y={h / 2 - 21} width="85" height="42" rx="8" fill="#143a34" stroke="#53ddc3"/>
      <text x="44" y={h / 2 + 4} textAnchor="middle" fill="#92f9e7" fontSize="12">#{center}</text>
      {sample.map((r, i) => <g key={r.id} role="button" tabIndex={0} className="graph-point"
        aria-label={'Open event ' + r.id} onKeyDown={e => { if (e.key === 'Enter') pick(r.id) }} onClick={() => pick(r.id)}
        transform={'translate(139 ' + (10 + i * 55) + ')'}>
        <title>{r.source + ' · ' + r.description}</title>
        <rect width="198" height="44" rx="8" fill="#1d2a39" stroke="#3e526b"/>
        <text x="10" y="17" fontSize="12" fill="#eee">#{r.id} · {r.category}</text>
        <text x="10" y="34" fontSize="11" fill="#a6b9d3">{r.reason.slice(0, 29)}</text>
      </g>)}
    </svg>
    <p>Closest {sample.length} matches. Select a node to follow its links.</p>
  </div>
}
