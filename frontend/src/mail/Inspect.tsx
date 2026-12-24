import { useState } from 'react'
import { json, request } from '../api.ts'
import { useSave } from '../shared.tsx'
import { Notice } from '../ui.tsx'

export type Link = { display: string; host: string; flags: string[] }
export type Artifact = { name: string; sha256: string; size: number; declared_type: string;
  detected?: string; flags?: string[]; entries?: { name: string; size: number }[] }
type Stats = { found: boolean; malicious: number; suspicious: number; total: number }

export function Reputation({ value, hash = false }: { value: string; hash?: boolean }) {
  const { run, saving, notice } = useSave()
  const [stats, setStats] = useState<Stats>()
  const key = value.replaceAll('[.]', '.')
  if (!hash && !/^[a-z0-9.-]+\.[a-z]{2,63}$/i.test(key)) return null
  return <div>
    <button className="btn" disabled={saving} onClick={() => {
      if (confirm('Send this ' + (hash ? 'SHA-256' : 'domain') + ' to VirusTotal for a report?\n' + value)) {
        void run(async () => setStats(await request<Stats>('inspect/reputation',
          json('POST', { kind: hash ? 'files' : 'domains', value: key, consent: true }))))
      }
    }}>Check VirusTotal</button>
    {notice}
    {stats && <p>{stats.found ? stats.malicious + ' malicious · ' + stats.suspicious + ' suspicious · ' + stats.total + ' engine results' : 'No report on file. Safety unknown.'}</p>}
  </div>
}

export function FileDetails({ item, enabled }: { item: Artifact; enabled: boolean }) {
  return <>
    <p>{item.detected ?? 'Legacy result'} · {item.size.toLocaleString()} bytes · Declared {item.declared_type}</p>
    <code>SHA-256 · {item.sha256}</code>
    {!!item.flags?.length && <Notice>{item.flags.join(' · ')}</Notice>}
    {!!item.entries?.length && <details><summary>Archive directory ({item.entries.length})</summary>
      {item.entries.map((f, i) => <p key={i}>{f.name} · {f.size.toLocaleString()} bytes</p>)}</details>}
    {enabled && <Reputation value={item.sha256} hash />}
  </>
}

import { Attach } from '../Workflow.tsx'
import type { ViewProps } from '../records.ts'

export function Inspect({ enabled,...props }: ViewProps & { enabled: boolean }) {
  const { run, saving, notice } = useSave()
  const [result, setResult] = useState<Artifact | Link>()
  return <details className="panel standalone">
    <summary>Inspect a URL or file separately</summary>
    <p>Local analysis only. These checks do not save the submitted data. ZIP inspection reads directory metadata only.</p>
    <form className="tools" onSubmit={e => {
      e.preventDefault()
      const url = new FormData(e.currentTarget).get('url')
      setResult(undefined)
      void run(async () => setResult(await request<Link>('inspect/url', json('POST', { url }))))
    }}>
      <input name="url" aria-label="URL to inspect" placeholder="https://example.test/path" autoComplete="off" required maxLength={2048} spellCheck={false} />
      <button disabled={saving} className="btn">Inspect URL</button>
    </form>
    <label>Inspect a file · up to 2 MiB<input type="file" disabled={saving} onChange={e => {
      const file = e.target.files?.[0]
      if (!file) return
      e.target.value = ''
      setResult(undefined)
      void run(async () => {
        if (file.size > 2097152) throw Error('File exceeds 2 MiB.')
        setResult(await request<Artifact>('inspect/file', { method: 'POST', body: file, headers: { 'X-Filename': encodeURIComponent(file.name) } }))
      })
    }}/></label>
    {notice}
    {result && <div className="finding review-result">
      {'host' in result ? <><code>{result.display}</code><p>{result.host} · {result.flags.join(' · ') || 'No structural flags'}</p>
        {enabled && <Reputation key={result.host} value={result.host} />}</> :
        <><h3>{result.name}</h3><FileDetails key={result.sha256} item={result} enabled={enabled} /></>}
      <Attach key={'host' in result?result.display:result.sha256} {...props} kind={'host' in result?'URL':'Hash'}
        value={'host' in result?result.display:result.sha256} context={('host' in result?result.host:result.name)+' · '+(result.flags??[]).join(', ')}/>
    </div>}
  </details>
}
