import { useState } from 'react'
import { Database, Save } from 'lucide-react'
import { json, request } from './api.ts'
import { Heading } from './ui.tsx'
import { useSave } from './shared.tsx'
import type { ViewProps } from './records.ts'

import { GuideAction } from './Guide.tsx'
import { Backup } from './Setup.tsx'

export function Settings({ workspace, onSave }: ViewProps) {
  const [check,setCheck]=useState('')
  const prefs = workspace.preferences
  const { run, saving, notice } = useSave()
  return <>
    <Heading title="Settings" description="These preferences apply to this local workspace." />
    <section className="lesson-banner panel">
      <div><h2>Guided investigation</h2><p>Practice with a synthetic message, a case and a simulated network.</p></div>
      <GuideAction action="active" onSave={onSave}>Restart guided case</GuideAction>
    </section>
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
      <h2><Database size={17} /> Local storage · BreachLab 0.3.0</h2>
      {workspace.desktop&&<>
        <Backup/>
        <button className="btn" disabled={saving} onClick={()=>{
          if(!confirm('Check the current version on GitHub? Only a public version file is requested.')) return
          setCheck('Checking…')
          void request<{latest:string;newer:boolean}>('desktop/version',{method:'POST'}).then(r=>
            setCheck((r.newer?'New source version available · ':'Latest version on main · ')+r.latest)
          ).catch(e=>setCheck(e.message))
        }}>Check for updates</button>
        {check&&<p role="status">{check}</p>}
      </>}
      <p>Back up before installing a new version. <a href="https://github.com/abdallanicholas-bot/BreachLab-/commits/main/" target="_blank" rel="noopener noreferrer">Review updates on GitHub ↗</a></p>
      <p>Reputation providers · {Object.keys(workspace.providers).join(', ') || 'Disabled'}. Each lookup requires confirmation.</p>
      <p>{workspace.storage} · Schema {workspace.schema} · {workspace.name} · {workspace.role}</p>
      <p>{workspace.protected ? 'Originals encrypted with age.' : 'Originals stored without encryption.'} Case notes, metadata and derived records require protected disk storage. A restart rotates the launch key. Named keys remain valid until revoked.</p>
    </section>
  </>
}
