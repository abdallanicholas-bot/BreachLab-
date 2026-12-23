import { Mail } from 'lucide-react'
import { formatTime, type Analysis, type Preferences } from '../records.ts'
import { DataTable } from '../shared.tsx'

export function Verdict({ value }: { value: string }) {
  const color = value === 'Elevated' ? 'coral' : value === 'Review' ? 'gold' : 'blue'
  return <span className={'tag ' + color}>{value}</span>
}

export function EmailTable({ items, prefs }: { items: Analysis[]; prefs: Preferences }) {
  return <DataTable label="Email analyses" items={items} link={row => '#/phishing/' + row.id}
    columns={[
      ['Subject', row => <><Mail size={16} />{row.title}</>],
      ['Source', row => row.source === 'file' ? 'EML file' : row.source === 'training' ? 'Simulation' : 'Pasted text'],
      ['Assessment', row => <Verdict value={row.assessment} />],
      ['Analyzed', row => formatTime(row.created_at, prefs)],
    ]}
    empty={<><Mail size={28} /><p>No matching analyses.</p></>} />
}
