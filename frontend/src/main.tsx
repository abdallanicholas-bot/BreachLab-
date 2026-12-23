import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { ArrowRight, Database, KeyRound } from 'lucide-react'
import '@fontsource-variable/inter'
import '@fontsource-variable/jetbrains-mono'
import './style.css'
import { ApiError, launchKey, request, setKey, type Workspace } from './api.ts'
import { pages, parseRoute } from './routes.ts'
import { Brand, Heading, Notice, Planned, Shell } from './ui.tsx'

const initialKey = launchKey()

function App() {
  const [route, setRoute] = useState(() => parseRoute(location.hash))
  const [workspace, setWorkspace] = useState<Workspace>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(Boolean(initialKey))

  function lock() {
    setKey('')
    setWorkspace(undefined)
    setError('')
  }

  async function unlock(key: string) {
    setError('')
    setBusy(true)
    try {
      const result = await request<Workspace>('workspace', {}, key)
      setKey(key)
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
      setRoute(parseRoute(location.hash))
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', navigate)
    return () => window.removeEventListener('hashchange', navigate)
  }, [])

  useEffect(() => { document.title = pages[route.page] + ' · BreachLab' }, [route.page])

  if (!workspace) return <div className="gate">
    <form className="panel" onSubmit={event => {
      event.preventDefault()
      void unlock(String(new FormData(event.currentTarget).get('key')).trim())
    }}>
      <Brand />
      <h1>Unlock workspace</h1>
      <p>Enter the key after #key= in the link printed by your local BreachLab server.</p>
      {error && <Notice error>{error}</Notice>}
      <label><KeyRound size={15} /> Launch key
        <input type="password" name="key" required autoComplete="off" autoFocus />
      </label>
      <button className="btn primary" disabled={busy}>{busy ? 'Connecting…' : 'Unlock'}<ArrowRight size={16} /></button>
    </form>
  </div>

  const { page } = route
  return <Shell page={page} lock={lock}>
    {page === 'dashboard' ? <>
      <Heading title="Workspace overview" description="Your local BreachLab environment." />
      <section className="panel planned"><Database size={32} />
        <h2>Local storage is ready</h2>
        <p>{workspace.storage} · Schema {workspace.schema}</p>
      </section>
    </> : <Planned page={page} />}
  </Shell>
}

createRoot(document.getElementById('root')!).render(<App />)
