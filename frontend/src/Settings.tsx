import { Database, Save } from 'lucide-react'
import { json, request } from './api.ts'
import { Heading } from './ui.tsx'
import { useSave } from './shared.tsx'
import type { ViewProps } from './records.ts'

export function Settings({ workspace, onSave }: ViewProps) {
  const prefs = workspace.preferences
  const { run, saving, notice } = useSave()
  return <>
    <Heading title="Settings" description="These preferences apply to this local workspace." />
    <form className="editor panel" onSubmit={e => {
      e.preventDefault()
      const fields = new FormData(e.currentTarget)
      void run(async () => {
        await request('preferences', json('PUT', { ...Object.fromEntries(fields), show_activity: fields.has('show_activity') }))
        await onSave('Preferences saved.')
      })
    }}>
      <h2>Display preferences</h2>
      <div className="pair">
        <label>Timestamp display<select name="time_zone" defaultValue={prefs.time_zone}>
          <option value="Local">Local time</option><option>UTC</option>
        </select></label>
        <label>Table density<select name="density" defaultValue={prefs.density}>
          <option>Comfortable</option><option>Compact</option>
        </select></label>
      </div>
      <label className="check"><input type="checkbox" name="show_activity" defaultChecked={prefs.show_activity} /> Show recent activity on the dashboard</label>
      <p>Hiding activity keeps the local audit history intact.</p>
      {notice}
      <div className="actions"><button disabled={saving} className="btn primary"><Save size={16} />Save preferences</button></div>
    </form>
    <section className="panel editor">
      <h2><Database size={17} /> Local storage</h2>
      <p>VirusTotal · {workspace.reputation ? 'Configured. Each lookup requires confirmation.' : 'Disabled. No external lookups.'}</p>
      <p>{workspace.storage} · Schema {workspace.schema} · {workspace.name} · {workspace.role}</p>
      <p>{workspace.protected ? 'Originals encrypted with age.' : 'Originals stored without encryption.'} Case notes, metadata and derived records require protected disk storage. A restart rotates the launch key. Named keys remain valid until revoked.</p>
    </section>
  </>
}
