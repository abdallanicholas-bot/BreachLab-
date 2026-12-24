import { useState } from 'react'
import { ArrowRight, CheckCircle, Power } from 'lucide-react'
import { json, request, setKey } from './api.ts'
import { Brand, Notice } from './ui.tsx'
import { useSave } from './shared.tsx'

export type SetupState = { setup:true; folder:string; version:string; analyst:string; external:boolean; protected:boolean; upgrade:boolean; error:string }

export function Stop() {
  const {run,notice,saving}=useSave()
  return <><button disabled={saving} className="btn" onClick={()=>{
    if(!confirm('Stop BreachLab for everyone using this local server? Save your changes first.')) return
    void run(async()=>{
      await request('desktop/stop',{method:'POST'})
      setKey('')
      location.hash=''
      document.body.replaceChildren()
      const message=document.createElement('h1')
      message.className='gate'
      message.textContent='BreachLab is shutting down. You can close this tab.'
      document.body.append(message)
    })
  }}><Power size={16}/>Stop BreachLab</button>{notice}</>
}

export function Backup() {
  const [file,set]=useState('')
  const {run,saving,notice}=useSave()
  return <details className="backup"><summary>Make an encrypted backup</summary>
    <form onSubmit={e=>{
      e.preventDefault()
      const form=e.currentTarget
      const password=new FormData(form).get('password')
      void run(async()=>{
        const result=await request<{file:string}>('desktop/backup', json('POST',{password}))
        set(result.file);form.reset()
      })
    }}>
      <p>Save the passphrase separately. Move the finished file to a safe location. Recovery requires the original vault passphrase too, if enabled.</p>
      <label>New backup passphrase<input name="password" type="password" required autoComplete="new-password" minLength={12}/></label>
      <button className="btn" disabled={saving}>{saving?'Saving…':'Create encrypted backup'}</button>
      {notice}{file&&<Notice>Saved · {file}</Notice>}
    </form>
  </details>
}

export function Setup({ state, ready }:{state:SetupState;ready:()=>void}) {
  const [step,go]=useState(state.protected?2:0)
  const [folder,setFolder]=useState(state.folder)
  const [name,setName]=useState(state.analyst)
  const [external,enable]=useState(state.external)
  const [source,restore]=useState('')
  const [restored,setRestored]=useState('')
  const unlocking=folder===restored && !!restored || folder===state.folder && state.protected
  const [problem,show]=useState('')
  const {run,saving,notice}=useSave()
  return <div className="welcome"><section className="panel block">
    <div className="actions"><Brand/><span className="label">v{state.version} · Local setup</span></div>
    <progress max={4} value={step+1} aria-label="Setup progress"/>
    {state.error&&<Notice error>{state.error}</Notice>}
    {step===0 && <>
      <h1>Welcome to BreachLab</h1>
      <p>Investigate email, connect forensic evidence and practice defensive decisions with synthetic incidents. This server runs only on your computer.</p>
      {state.upgrade&&<Notice>Update detected. A private local copy is created before upgrading your database. Make an encrypted backup first.</Notice>}
      {state.upgrade&&<Backup/>}
      <button className="btn primary" onClick={()=>go(1)}>Start setup <ArrowRight size={16}/></button>
    </>}
    {step===1&&<>
      <h1>Choose a workspace</h1>
      <label>Workspace folder<input value={folder} onChange={e=>setFolder(e.target.value)} required/></label>
      <p>Keep the recommended location or paste a full local folder path. Use an encrypted disk. Original files, notes and account information stay here.</p>
      <details><summary>Restore a backup into a new folder</summary>
        <label>Full path to a trusted .age backup<input value={source} onChange={e=>restore(e.target.value)}/></label>
        <p>Enter an empty workspace folder above. The next step will request your backup passphrase.</p>
      </details>
      <label>Local analyst name<input maxLength={40} value={name} onChange={e=>setName(e.target.value)}/></label>
      <p>This name identifies your work in the audit history. This launch grants full local access. Separate reviewer keys allow reading every case report.</p>
      <button className="btn primary" disabled={!folder.trim()||!name.trim()} onClick={()=>go(2)}>Privacy and security <ArrowRight size={16}/></button>
    </>}
    {step===2&&<>
      <h1>{source?'Restore your workspace':unlocking?'Unlock your evidence':'Privacy and security'}</h1>
      {restored && restored===folder && !source && <Notice>Backup restored. Enter the original evidence passphrase to open this copy.</Notice>}
      <p>Only enable external reports if you have configured provider keys. You will confirm the exact domain, IP, file digest or entire URL before each request.</p>
      <form className="guide-steps" onSubmit={e=>{
        e.preventDefault()
        const form=e.currentTarget
        const fields=new FormData(form)
        const password=String(fields.get('password')||'')
        if(!source&&!unlocking&&password!==fields.get('confirm')) return show('The passphrases differ.')
        show('')
        void run(async()=>{
          const response=await request<{ready:boolean; unlock?:boolean}>('desktop/prepare',
            json('POST',{folder,analyst:name,external,password,restore:source}))
          if (response.unlock) {
            form.reset()
            setRestored(folder)
            restore('')
          } else if (response.ready) go(3)
        })
      }}>
        <label className="check"><input type="checkbox" checked={external} onChange={e=>enable(e.target.checked)}/>Allow optional provider reports</label>
        <label>{source?'Backup passphrase':unlocking?'Evidence passphrase':'Protect original evidence with a passphrase (optional)'}
          <input type="password" name="password" required={unlocking||!!source} minLength={12} maxLength={512} autoComplete="off"/></label>
        {!source&&!unlocking&&<label>Confirm optional passphrase<input type="password" name="confirm" autoComplete="new-password"/></label>}
        <p>Use at least 12 characters. There is no reset. Metadata and derived text stay unencrypted. An existing database is backed up before migrations.</p>
        {problem&&<Notice error>{problem}</Notice>}
        <button className="btn primary" disabled={saving}>{saving?'Checking storage and starting BreachLab…':'Open workspace'}</button>
      </form>
    </>}
    {step===3&&<>
      <h1><CheckCircle size={24}/> Workspace ready</h1>
      <p>Database access and local server startup passed. Use Stop BreachLab when finished so the server closes cleanly.</p>
      <button className="btn primary" onClick={ready}>Launch BreachLab <ArrowRight size={17}/></button>
    </>}
    {notice}
    <div className="actions">{step>0&&step<3&&<button className="btn" disabled={saving} onClick={()=>go(step-1)}>Back</button>}<Stop/></div>
    <details><summary>Technical details</summary><p>{location.origin} · {folder} · SQLite · BreachLab {state.version}. If you cannot start, verify free disk space and write access to this folder.</p></details>
  </section></div>
}
