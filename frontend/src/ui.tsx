import { useEffect, useState, type ReactNode } from 'react'
import {
  AlertCircle, ChevronRight, FileChartColumn, Fingerprint, FolderOpen, LayoutDashboard,
  LockKeyhole, MailWarning, Menu, Network, Settings2, X, type LucideIcon,
} from 'lucide-react'
import { pages, type Page } from './routes.ts'

export const icons: Record<Page, LucideIcon> = {
  dashboard: LayoutDashboard,
  range: Network,
  forensics: Fingerprint,
  phishing: MailWarning,
  investigations: FolderOpen,
  reports: FileChartColumn,
  settings: Settings2,
}

export function Brand() {
  return <span className="brand">
    <svg width="33" height="36" viewBox="0 0 36 38" fill="none" aria-hidden="true">
      <path d="M18 1 34 9v12L18 37 2 21V9L18 1Z" fill="currentColor" />
      <path d="m9 12 9-4 9 4v4l-3 2 3 2-9 9-9-9v-8Zm5 3v2l7-3-3-1.5L14 15Zm2 6 2 2 4-4-6 2Z" fill="#09212a" fillRule="evenodd"/>
    </svg>
    BreachLab
  </span>
}

export function Notice({ children, error = false }: { children: ReactNode; error?: boolean }) {
  return <div className={'notice' + (error ? ' error' : '')} role={error ? 'alert' : 'status'}>
    <AlertCircle size={17} /> <div>{children}</div>
  </div>
}

export function Heading({ title, description, children }: { title: string; description: string; children?: ReactNode }) {
  return <div className="heading">
    <div><h1>{title}</h1><p>{description}</p></div>
    {children}
  </div>
}

export function Shell({ page, lock, children }: { page: Page; lock: () => void; children: ReactNode }) {
  const [showNav, setShowNav] = useState(false)
  useEffect(() => {
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') setShowNav(false) }
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [])
  function link(destination: Page) {
    const Icon = icons[destination]
    return <a key={destination} href={'#/' + destination} onClick={() => setShowNav(false)}
      aria-current={destination === page ? 'page' : undefined}>
      <Icon size={18} />{pages[destination]}
    </a>
  }
  return <div className={'shell' + (showNav ? ' expanded' : '')}>
    {showNav && <button className="shade" aria-label="Close navigation" onClick={() => setShowNav(false)} />}
    <aside>
      <a href="#/dashboard" className="wordmark" onClick={() => setShowNav(false)}><Brand /></a>
      <nav aria-label="Workspace">
        <span className="label">Workspace</span>
        {link('dashboard')}{link('investigations')}{link('reports')}
        <span className="label">Tools</span>
        {link('phishing')}{link('forensics')}{link('range')}
        <div className="bottom">{link('settings')}
          <button onClick={lock}><LockKeyhole size={17} />Lock workspace</button>
        </div>
      </nav>
    </aside>
    <div className="content">
      <header>
        <button className="menu icon" aria-label="Toggle navigation" aria-expanded={showNav}
          onClick={() => setShowNav(!showNav)}>{showNav ? <X /> : <Menu />}</button>
        <span className="crumb">Workspace <ChevronRight size={14} /></span>
        <span>{pages[page]}</span>
        <span className="local"><i />Local workspace</span>
      </header>
      <main>{children}</main>
    </div>
  </div>
}

export function Planned({ page }: { page: Page }) {
  const Icon = icons[page]
  const descriptions: Record<Page, string> = {
    range: 'Build virtual networks and rehearse defensive changes with synthetic events.',
    forensics: 'Examine evidence, verify integrity and follow activity across a timeline.',
    phishing: 'Examine an email, its authentication headers, links and attachment metadata.',
    reports: 'Combine verified observations and analyst conclusions in a case report.',
    investigations: 'Organize evidence and observations into separate cases.',
    settings: 'Manage local workspace preferences.',
    dashboard: 'Review your local workspace.',
  }
  return <section className="panel planned">
    <Icon size={36} /><span className="label">Planned module</span>
    <h1>{pages[page]}</h1><p>{descriptions[page]}</p>
    <a className="btn" href="#/dashboard">Back to dashboard</a>
  </section>
}
