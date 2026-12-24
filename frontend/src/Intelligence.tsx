import { Attach } from './Workflow.tsx'
import { Inventory, IndicatorView, SaveIndicator } from './Inventory.tsx'
import { useState } from 'react'
import { Search, ShieldCheck } from 'lucide-react'
import { json, request } from './api.ts'
import { Heading } from './ui.tsx'
import { useSave } from './shared.tsx'
import type { ViewProps } from './records.ts'
import './intelligence.css'

export type Result = {
  kind: string; value: string; provider?: string; source: string; timestamp: string
  facts: Record<string,string>; related?: [string,string][]
  findings: { title:string; detail:string; severity:string; confidence:string; timestamp:string;
    source:string; evidence:string; next_step:string }[]
}

export function Assessment({ result }: { result: Result }) {
  return <div className="assessment-card">
    <div className="actions"><span className="tag mint">{result.source}</span><strong>{result.provider}</strong>
      <p>{result.timestamp}</p></div>
    <h3 className="mono">{result.value}</h3>
    <dl className="intel-facts">{Object.entries(result.facts).map(([k,v]) =>
      <div key={k}><dt>{k.replaceAll('_',' ')}</dt><dd>{v}</dd></div>)}</dl>
    {result.findings.map((f,i) => <div key={i} className="finding">
      <h3>{f.title}</h3>
      <p><strong>{f.severity} severity · {f.confidence} confidence</strong> · {f.source} · {f.timestamp}</p>
      <p>{f.detail}</p><code>{f.evidence}</code><p>{f.next_step}</p>
    </div>)}
  </div>
}

export function Providers({ result, workspace }: ViewProps & {result:Result}) {
  const [response, set] = useState<Result>()
  const [force, refresh] = useState(false)
  const { saving, run, notice } = useSave()
  const available = Object.entries(workspace.providers).filter(([,kinds]) => kinds.includes(result.kind))
  if (!available.length) return <p>No external provider enabled for this type. Local checks make no network requests.</p>
  return <section className="panel block">
    <h2>Optional reputation reports</h2>
    <p>These providers receive the selected value and network metadata. Full URLs may include secrets. Lookup history is saved locally. Country is approximate.</p>
    <label className="check"><input type="checkbox" checked={force} onChange={e => refresh(e.target.checked)}/>Refresh even if cached within six hours</label>
    <div className="actions">{available.map(([provider]) =>
      <button className="btn" disabled={saving} key={provider} onClick={() => {
        if (!confirm('Allow ' + provider + ' to receive this ' + (result.kind === 'URL' ? 'entire URL including query' : result.kind) + '?\n\n' + result.value)) return
        set(undefined)
        void run(async () => set(await request<Result>('inspect/lookup',json('POST',
          {kind:result.kind,value:result.value,provider,consent:true,refresh:force}))))
      }}>Check {provider}</button>)}</div>
    {notice}{response && <Assessment result={response}/>}
  </section>
}

function Workbench(props: ViewProps) {
  const [kind, choose] = useState('Domain')
  const [result, set] = useState<Result>()
  const { run, saving, notice } = useSave()
  const cert = kind === 'Certificate'
  return <div className="intel-layout">
    <form key={kind} className="panel block" onSubmit={e => {
      e.preventDefault()
      const fields = new FormData(e.currentTarget)
      const value = String(fields.get('subject'))
      set(undefined)
      void run(async () => {
        set(await request<Result>(cert ? 'intel/certificate' : 'intel/analyze',
          json('POST', cert ? { pem:value } : {kind,value,expected:String(fields.get('expected') || ''),
            redirects:String(fields.get('chain') || '').split('\n').filter(s => s.trim())})))
      })
    }}>
      <h2><ShieldCheck size={18}/> Local investigation</h2>
      <label>Indicator type<select value={kind} disabled={saving} onChange={e => { choose(e.target.value); set(undefined) }}>
        {['Domain','IP','URL','Hash','Certificate'].map(k => <option key={k}>{k}</option>)}</select></label>
      <label>{cert ? 'Public PEM certificate' : kind === 'IP' ? 'IPv4 or IPv6 address' : kind + ' to inspect'}
        {cert ? <textarea name="subject" required rows={7} maxLength={32768}/> :
          <input name="subject" maxLength={2048} autoComplete="off" spellCheck={false} required/>}</label>
      {['URL','Domain'].includes(kind) && <label>Expected domain (optional)<input name="expected" placeholder="example.org" maxLength={253}/></label>}
      {kind === 'URL' && <label>Observed redirects (optional)<textarea name="chain" placeholder="One URL per line from a trusted capture. Up to ten." /></label>}
      <button className="btn primary" disabled={saving}><Search size={16}/>{saving ? 'Checking…' : 'Analyze locally'}</button>
      <p>No links opened or DNS requests made. Local results are temporary until saved.</p>{notice}
    </form>
    <div className="intelligence-results">{result ? <>
      <section className="panel block"><Assessment result={result}/><SaveIndicator {...result}/>
        <Attach {...props} kind={result.kind} value={result.value} context={[result.source+' · '+result.timestamp,...Object.entries(result.facts).map(a=>a.join(' · ')),...result.findings.map(f=>f.title+' · '+f.severity+' · '+f.confidence+' confidence')].join('\n')}/></section>
      <Providers key={result.timestamp} {...props} result={result}/>
    </> : <div className="panel empty">
      <h2>Start with one indicator</h2><p>Compare a domain with an expected name, inspect a link without opening it, or check a certificate’s identity and validity dates.</p>
    </div>}</div>
  </div>
}

export function Intelligence({ id, ...props }: ViewProps & { id:string }) {
  return <>
    <Heading title="Threat Intelligence" description="Inspect indicators and review attributed reports."/>
    <div className="actions intel-tabs"><a className={'btn '+(!id?'primary':'')} href="#/intelligence">Inspect</a>
      <a className={'btn '+(id?'primary':'')} href="#/intelligence/inventory">Indicator inventory</a></div>
    {!id ? <Workbench {...props}/> : id==='inventory' ? <Inventory/> : <IndicatorView {...props} id={id}/>}
  </>
}
