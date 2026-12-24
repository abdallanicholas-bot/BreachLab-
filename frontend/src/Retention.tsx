import { json, request } from './api.ts'
import type { Evidence } from './Forensics.tsx'
import { useSave } from './shared.tsx'

export function Retention({ item, refresh }: { item: Evidence; refresh: () => void }) {
  const { saving, run, notice } = useSave()
  const path = 'evidence/' + item.id
  if (item.phase === 'Removed') return <p>Original removed. Metadata, derived records and custody history remain.</p>
  function change(action: string) {
    const confirmation = action === 'Remove' ? prompt('Permanently remove original bytes from every linked case? Derived data and backups remain. Type this evidence ID to confirm.\n' + item.id) : ''
    if (confirmation === null) return
    void run(async () => {
      await request(path + '/retention', json('POST', { action, confirmation }))
      refresh()
    })
  }
  return <details>
    <summary>Original evidence controls</summary>
    <p>Changes affect all linked cases. Archiving pauses new indexing. Removal keeps derived records and earlier backups.</p>
    <div className="actions">
      <button className="btn" disabled={saving} onClick={() => change(item.phase === 'Active' ? 'Archive' : 'Restore')}>{item.phase === 'Active' ? 'Archive' : 'Restore original'}</button>
      {item.phase === 'Archived' && <button className="btn" disabled={saving} onClick={() => change('Remove')}>Remove original</button>}
    </div>
    <form className="tools" onSubmit={event => {
      event.preventDefault()
      const form = event.currentTarget
      const password = String(new FormData(form).get('password'))
      void run(async () => {
        const response = await fetch('/api/' + path + '/export', { ...json('POST', { password }), credentials: 'omit', redirect: 'error',
          headers: { Authorization: 'Bearer ' + sessionStorage.getItem('breachlab-key'), 'Content-Type': 'application/json' } })
        if (!response.ok) throw Error('Export failed. Verify access and integrity.')
        const a = document.createElement('a')
        a.href = URL.createObjectURL(await response.blob())
        a.download = item.id + '.age'
        a.click()
        setTimeout(() => URL.revokeObjectURL(a.href), 3000)
        form.reset()
        refresh()
      })
    }}>
      <input aria-label="Export passphrase" name="password" type="password" placeholder="New passphrase · 12+ characters" autoComplete="new-password" minLength={12} maxLength={512} required/>
      <button className="btn" disabled={saving}>Export encrypted original</button>
    </form>{notice}
  </details>
}
