import { Activity, ArrowRight, CheckCheck, Database, FolderOpen, MailSearch, Settings2 } from 'lucide-react'
import { CaseTable, NewCase } from './Cases.tsx'
import { GuideAction } from './Guide.tsx'
import { Heading } from './ui.tsx'
import { formatTime, type ViewProps, type Workspace } from './records.ts'
import './workspace.css'

function StackArt() {
  return <svg className="stack-art" viewBox="0 0 430 200" fill="none" aria-hidden="true">
    <defs>
      <linearGradient id="sheet" x1="0" y1="0" x2="1" y2=".85">
        <stop stopColor="#2e988e" /><stop offset="1" stopColor="#0e3642" />
      </linearGradient>
      <pattern id="lattice" width="64" height="32" patternUnits="userSpaceOnUse">
        <path d="M0 16 32 0l32 16-32 16Z" stroke="#69efd3" strokeWidth=".65" opacity=".21"/>
        <circle cx="32" r="1.4" fill="#8dffe4" opacity=".45"/>
      </pattern>
      <path id="layer" d="M132 101q-6-3 0-6l90-45q6-3 12 0l90 45q6 3 0 6l-90 45q-6 3-12 0Z"/>
    </defs>
    <path fill="url(#lattice)" d="M0 0h430v200H0z"/>
    <g stroke="#42b9ac" strokeWidth="1.1">
      <path d="m72 68 64 32-64 32H32m315-81-48 24 48 24h60M118 30l44 22m214 97-58-29"/>
      {[[72,68],[32,132],[118,30],[347,51],[407,99],[376,149]].map(([x,y]) =>
        <circle key={x} cx={x} cy={y} r="3.5" fill="#154746" stroke="#94ffdc" />)}
      <use href="#layer" y="42" fill="#0b2d36" />
      <use href="#layer" y="31" fill="#1b5e5b" />
      <use href="#layer" y="20" fill="url(#sheet)" stroke="#66d3be" />
      <use href="#layer" y="9" fill="#236562" />
      <use href="#layer" y="-2" fill="url(#sheet)" stroke="#9cfbe0" />
    </g>
    <g transform="translate(176 96) matrix(1 -.5 1 .5 0 0)" stroke="#acffe3" strokeWidth="2.5" strokeLinejoin="round">
      <rect x="-7" y="-5" width="74" height="53" rx="5" fill="#1e7972" />
      <path d="m-5 45 25-24m45 24L40 21" />
      <path d="m-5-3 35 31L65-3Z" fill="#74e9c4" />
    </g>
    <path d="M228 13v33m0 105v40M130 107v33m195-33v33" stroke="#89f9db" strokeDasharray="2 4" />
  </svg>
}

function RecentActivity({ workspace }: { workspace: Workspace }) {
  return <section className="panel">
    <div className="panel-head"><h2>Recent activity</h2><Activity size={17} /></div>
    {!workspace.activity.length ? <div className="empty">
      <Activity size={30} /><h3>No activity yet</h3><p>Changes to this workspace will appear here.</p>
    </div> :
      <ul className="feed">{workspace.activity.slice(0, 5).map(event => {
        const record = workspace.cases.find(c => c.id === event.target)
        const analysis = workspace.analyses.find(a => a.id === event.target)
        const lab = workspace.labs.find(l => l.id === event.target)
        const Icon = record ? FolderOpen : analysis ? MailSearch : Settings2
        const href = record ? '#/investigations/' + record.id : analysis ? '#/phishing/' + analysis.id : lab ? '#/range/' + lab.id : '#/settings'
        return <li key={event.id}>
          <a href={href}>
            <Icon size={16} />
            <span>{event.action}
              <small>{record?.name ?? analysis?.title ?? lab?.name}</small>
              <time>{event.actor} · {formatTime(event.created_at, workspace.preferences)}</time>
            </span>
          </a>
        </li>
      })}</ul>}
  </section>
}

export function Dashboard({ workspace, onSave }: ViewProps) {
  const welcome = workspace.guide === 'new'
  const { totals } = workspace
  const { cases, preferences, analyses } = workspace
  const closed = cases.filter(row => row.status === 'Closed').length
  const metrics = [
    { title: 'Active investigations', value: cases.length - closed, icon: FolderOpen, color: 'mint' },
    { title: 'Cases closed', value: closed, icon: CheckCheck, color: 'blue' },
    { title: 'Email analyses', value: analyses.length, icon: MailSearch, color: 'violet' },
    { title: 'Evidence items', value: workspace.evidence_count, icon: Database, color: 'gold' },
  ]
  return <>
    <Heading title="Workspace overview" description="Investigations, evidence and recent activity on this computer."><NewCase /></Heading>
    <div className="metrics">
      {metrics.map(({ title, value, icon: Icon, color }) => <div className="panel metric" key={title}>
        <span className="metric-title">{title}</span>
        <strong>{value.toLocaleString()}</strong>
        <span className={'tile ' + color}><Icon size={19} /></span>
      </div>)}
    </div>
    <section className="panel feature">
      <StackArt />
      <div>
        {welcome ? <>
          <span className="label">Welcome to BreachLab</span>
          <h2>Follow one message through a case</h2>
          <p>Inspect a training email in Phishing Analysis, verify it in Forensics and practice containment in the simulated Cyber Range. Bring your findings together in a report.</p>
          <div className="guide-actions">
            <GuideAction onSave={onSave} action="active">Start guided case</GuideAction>
            <GuideAction onSave={onSave} action="skipped">Skip guide</GuideAction>
          </div>
        </> : <>
        <span className="label">Phishing analysis</span>
        <h2>Investigate a suspicious email</h2>
        <p>Inspect headers, links and attachment hashes locally. Upload an .eml file or try the training message.</p>
        </>}
        <a className="btn" href="#/phishing"><MailSearch size={16} />Analyze email</a>
      </div>
    </section>
    {(totals.indicators > 0 || totals.events > 0) && <div className="case-bar">
      <span className="label">Across cases</span>
      <a href="#/intelligence">{totals.indicators.toLocaleString()} indicators · {totals.high.toLocaleString()} high or critical →</a>
      <a href="#/forensics">{totals.events.toLocaleString()} timeline events →</a>
    </div>}
    {workspace.labs.length > 0 && <div className="case-bar"><span className="label">Saved labs · {workspace.labs.length}</span>
      {workspace.labs.slice(0, 3).map(lab => <a key={lab.id} href={'#/range/' + lab.id}>{lab.name} →</a>)}</div>}
    <div className={preferences.show_activity ? 'split' : ''}>
      <section className="panel">
        <div className="panel-head"><h2>Recent investigations</h2><a href="#/investigations">View all <ArrowRight size={14} /></a></div>
        <CaseTable items={cases.slice(0, 5)} recent prefs={preferences} />
      </section>
      {preferences.show_activity && <RecentActivity workspace={workspace} />}
    </div>
  </>
}
