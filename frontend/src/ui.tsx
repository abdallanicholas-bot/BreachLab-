import { useEffect, useState, type ReactNode } from 'react'
import {
  AlertCircle, Radar, ChevronRight, FileChartColumn, Fingerprint, FolderOpen, LayoutDashboard,
  LockKeyhole, MailWarning, Menu, Network, Settings2, X, type LucideIcon,
} from 'lucide-react'
import { pages, type Page } from './routes.ts'

export const icons: Record<Page, LucideIcon> = {
  dashboard: LayoutDashboard,
  intelligence: Radar,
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

export function Shell({ page, lock, children,stop }: { stop?:ReactNode; page: Page; lock: () => void; children: ReactNode }) {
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
    <a className="skip-nav" href="#content" onClick={event => {
      event.preventDefault()
      setShowNav(false)
      document.getElementById('content')?.focus()
    }}>Skip to content</a>
    {showNav && <button className="shade" aria-label="Close navigation" onClick={() => setShowNav(false)} />}
    <aside>
      <a href="#/dashboard" className="wordmark" onClick={() => setShowNav(false)}><Brand /></a>
      <nav aria-label="Workspace">
        <span className="label">Workspace</span>
        {link('dashboard')}{link('investigations')}{link('reports')}
        <span className="label">Tools</span>
        {link('intelligence')}{link('phishing')}{link('forensics')}{link('range')}
        <div className="bottom">{link('settings')}{stop}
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
      <main id="content" tabIndex={-1}>{children}</main>
    </div>
  </div>
}
