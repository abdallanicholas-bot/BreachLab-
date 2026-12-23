import { Activity, ArrowRight, CheckCheck, Database, FolderOpen, FolderPlus, MailSearch, Settings2 } from 'lucide-react'
import { CaseTable, NewCase } from './Cases.tsx'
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
      <path d="M-5-9h31l7 8h34v48H-5Z" fill="#175156"/>
      <path d="M-5 47 4 10h72l-9 37Z" fill="#74e9c4" />
      <path d="M15 20h21m-23 7h32" stroke="#185955"/>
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
        const Icon = record ? FolderOpen : analysis ? MailSearch : Settings2
        const href = record ? '#/investigations/' + record.id : analysis ? '#/phishing/' + analysis.id : '#/settings'
        return <li key={event.id}>
          <a href={href}>
            <Icon size={16} />
            <span>{event.action}
              <small>{record?.name ?? analysis?.title}</small>
              <time>{formatTime(event.created_at, workspace.preferences)}</time>
            </span>
          </a>
        </li>
      })}</ul>}
  </section>
}

export function Dashboard({ workspace }: ViewProps) {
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
        <span className="label">Case management</span>
        <h2>Keep your investigation in one place</h2>
        <p>Record what happened, track decisions and organize notes by incident.</p>
        <a className="btn" href="#/investigations"><FolderPlus size={16} />Open investigations</a>
      </div>
    </section>
    <div className={preferences.show_activity ? 'split' : ''}>
      <section className="panel">
        <div className="panel-head"><h2>Recent investigations</h2><a href="#/investigations">View all <ArrowRight size={14} /></a></div>
        <CaseTable items={cases.slice(0, 5)} recent prefs={preferences} />
      </section>
      {preferences.show_activity && <RecentActivity workspace={workspace} />}
    </div>
  </>
}
