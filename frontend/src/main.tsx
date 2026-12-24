import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { ArrowRight, KeyRound, X } from 'lucide-react'
import '@fontsource-variable/inter'
import '@fontsource-variable/jetbrains-mono'
import './style.css'
import { ApiError, hasKey, launchKey, request, setKey } from './api.ts'
import type { Workspace } from './records.ts'
import { CaseEditor, CaseIndex } from './Cases.tsx'
import { Reports } from './Reports.tsx'
import { Range } from './range/Range.tsx'
import { Forensics } from './Forensics.tsx'
import { Guide } from './Guide.tsx'
import { Dashboard } from './Dashboard.tsx'
import { Intelligence } from './Intelligence.tsx'
import { Settings } from './Settings.tsx'
import { Inbox } from './mail/Inbox.tsx'
import { Review } from './mail/Review.tsx'
import { pages, parseRoute } from './routes.ts'
import { Brand, Notice, Shell } from './ui.tsx'

import { Setup, Stop, type SetupState } from './Setup.tsx'
const initialKey = launchKey()

function App() {
  const [route, setRoute] = useState(() => parseRoute(location.hash))
  const [setup, prepare] = useState<SetupState>()
  const [workspace, setWorkspace] = useState<Workspace>()
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')
  const [busy, setBusy] = useState(Boolean(initialKey))

  function lock() {
    setToast('')
    setKey('')
    setWorkspace(undefined)
    prepare(undefined)
    setError('')
  }

  async function onSave(message: string, target?: string) {
    try {
      const latest = await request<Workspace>('workspace')
      if (hasKey()) {
        setWorkspace(latest)
        setToast(message)
        if (target) location.hash = '#/' + target
      }
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 401)) {
        setToast('Saved. Refresh this tab to reload the workspace.')
        if (target) location.hash = '#/' + target
      }
    }
  }

  useEffect(() => {
    if (!toast) return
    const handle = setTimeout(() => setToast(''), 4500)
    return () => clearTimeout(handle)
  }, [toast])

  async function unlock(key: string) {
    setError('')
    setBusy(true)
    try {
      if(key.startsWith('start:')) {
        const ticket=await request<{key:string}>('start',{method:'POST'},key.slice(6))
        key=ticket.key
      }
      const result = await request<Workspace|SetupState>('workspace', {}, key)
      setKey(key)
      if('setup' in result) {prepare(result);return}
      prepare(undefined)
      setWorkspace(result)
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) lock()
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    if (initialKey) void unlock(initialKey)
    function navigate() {
      if (location.hash.startsWith('#key=')) {
        lock()
        void unlock(launchKey())
      }
      setRoute(parseRoute(location.hash))
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', navigate)
    window.addEventListener('session-expired', lock)
    return () => {
      window.removeEventListener('hashchange', navigate)
      window.removeEventListener('session-expired', lock)
    }
  }, [])

  useEffect(() => { document.title = pages[route.page] + ' · BreachLab' }, [route.page])

  if (setup) return <Setup state={setup} ready={()=>void unlock(launchKey())}/>
  if (!workspace) return <div className="gate">
    <form className="panel" onSubmit={event => {
      event.preventDefault()
      void unlock(String(new FormData(event.currentTarget).get('key')).trim())
    }}>
      <Brand />
      <h1>Unlock workspace</h1>
      <p>Use your account key or enter the text after #key= in your server’s private launch link.</p>
      {error && <Notice error>{error}</Notice>}
      <label><KeyRound size={15} /> Launch key
        <input type="password" name="key" required autoComplete="off" autoFocus />
      </label>
      <button className="btn primary" disabled={busy}>{busy ? 'Connecting…' : 'Unlock'}<ArrowRight size={16} /></button>
    </form>
  </div>

  const { page, id } = route
  const props = { workspace, onSave }
  if (workspace.role === 'reviewer') return <>
    <header><Brand /><span className="local">{workspace.name} · Reviewer</span><button className="btn" onClick={lock}>Lock</button></header>
    <main><Reports {...props} id={id} /></main>
  </>
  function view() {
    switch (page) {
      case 'dashboard': return <Dashboard {...props} />
      case 'investigations': return id ? <CaseEditor key={id} id={id} {...props} /> : <CaseIndex {...props} />
      case 'phishing': return id === 'training' ? <Inbox lesson key="training" {...props} /> : id ? <Review key={id} {...props} id={id} /> : <Inbox {...props} />
      case 'forensics': return <Forensics key={id} id={id} {...props} />
      case 'range': return <Range key={id} id={id} {...props} />
      case 'intelligence': return <Intelligence id={id} key={id} {...props} />
      case 'settings': return <Settings {...props} />
      case 'reports': return <Reports {...props} id={id} />
    }
  }
  return <Shell page={page} lock={lock} stop={workspace.desktop?<Stop/>:undefined}>
    {toast && <div className="toast" role="status">{toast}
      <button aria-label="Dismiss notification" onClick={() => setToast('')}><X size={16}/></button>
    </div>}
    <Guide {...props} page={page} id={id} />
    <div className={workspace.preferences.density.toLowerCase()}>{view()}</div>
  </Shell>
}

createRoot(document.getElementById('root')!).render(<App />)
