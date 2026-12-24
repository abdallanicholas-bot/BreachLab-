import { useEffect, useState, type ReactNode } from 'react'
import { ArrowUpRight, ChevronLeft, ChevronRight, Search } from 'lucide-react'
import { request } from './api.ts'
import { Notice } from './ui.tsx'

export function useRecord<T>(path: string | null) {
  const [record, setRecord] = useState<{ path: string; data?: T; error: string }>()
  useEffect(() => {
    if (!path) return
    let current = true
    const controller = new AbortController()
    request<T>(path, { signal: controller.signal }).then(value => { if (current) setRecord({ path, data: value, error: '' }) })
      .catch(e => { if (current) setRecord({ path, error: e.message }) })
    return () => { current = false; controller.abort() }
  }, [path])
  // Preserve expanded evidence and unsaved notes while refreshing the same resource.
  const resource = (value: string) => value.replace(/[?&]v=\d+$/, '')
  return record && path && resource(record.path) === resource(path) ? record : { data: undefined, error: '' }
}

export function DataTable<T extends { id: string }>({ columns, items, link, empty, label }: {
  columns: [string, (item: T) => ReactNode][]
  items: T[]
  link: (item: T) => string
  empty: ReactNode
  label: string
}) {
  const [index, setIndex] = useState(0)
  const size = 12
  const count = Math.ceil(items.length / size)
  const page = Math.min(index, count - 1)
  if (!items.length) return <div className="empty">{empty}</div>
  return <>
    <div className="table-wrap">
      <table aria-label={label}>
        <thead><tr>{columns.map(([name]) => <th key={name}>{name}</th>)}<th aria-label="Open" /></tr></thead>
        <tbody>{items.slice(page * size, (page + 1) * size).map(item =>
          <tr key={item.id}>
            {columns.map(([name, field], n) => <td key={name} data-label={name}>
              {n === 0 ? <a className="row-link" href={link(item)}>{field(item)}</a> : field(item)}
            </td>)}
            <td><ArrowUpRight size={15} /></td>
          </tr>)}
        </tbody>
      </table>
    </div>
    {count > 1 && <div className="pager">
      <button className="icon" aria-label="Previous page" disabled={!page} onClick={() => setIndex(page - 1)}><ChevronLeft size={15}/></button>
      {page + 1} / {count}
      <button className="icon" aria-label="Next page" disabled={page + 1 === count} onClick={() => setIndex(page + 1)}><ChevronRight size={15}/></button>
    </div>}
  </>
}

export function SearchInput({ placeholder, value, onChange }: {
  placeholder: string; value: string; onChange: (text: string) => void
}) {
  return <div className="search">
    <Search size={17} />
    <input type="search" placeholder={placeholder} aria-label={placeholder}
      value={value} onChange={e => onChange(e.target.value)} />
  </div>
}

export function useSave() {
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  async function run(action: () => Promise<void>) {
    setSaving(true)
    setError('')
    try {
      await action()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setSaving(false)
    }
  }
  return { saving, run, notice: error && <Notice error>{error}</Notice> }
}
