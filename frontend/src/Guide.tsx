import { json, request } from './api.ts'
import type { ViewProps } from './records.ts'
import type { Page } from './routes.ts'
import { useSave } from './shared.tsx'

type Choice = 'active' | 'skipped' | 'finished'

export function GuideAction({ onSave, action, children }: Pick<ViewProps, 'onSave'> & {
  action: Choice; children: string
}) {
  const { run, saving, notice } = useSave()
  const messages = {
    active: 'Training guide started.', finished: 'Guide completed.', skipped: 'Guide hidden. Restart from Settings.',
  }
  return <>
    <button type="button" disabled={saving} className={action === 'skipped' ? 'btn' : 'btn primary'}
      onClick={() => void run(async () => {
        await request('guide', json('PUT', { state: action }))
        await onSave(messages[action], action === 'active' ? 'phishing/training' : undefined)
      })}>{children}</button>
    {notice}
  </>
}

function Directions({ page, id }: {page: Page; id: string}) {
  if (page === 'phishing' && id === 'training') return <>
    <h2>1 / 5 · Inspect a message</h2>
    <p>Read the synthetic email below. Compare From with Reply-To. Select Analyze email to save this sample in your workspace. Leave external lookups off.</p>
  </>
  if (page === 'phishing' && id) return <>
    <h2>2 / 5 · Open a training case</h2>
    <p>Find the reported SPF failure and inspect the URLs. A mismatch alone cannot prove fraud. Choose A new investigation, name it Training case and select Create and link.</p>
  </>
  if (page === 'investigations' && id && id !== 'new') return <>
    <h2>3 / 5 · Record a finding</h2>
    <p>Keep training material separate from real incidents. Note the domains you observed, save your changes, then inspect the original message.</p>
    <a href={'#/forensics/' + id}>Review sources →</a>
  </>
  if (page === 'forensics' && id) return <>
    <h2>3 / 5 · Check the evidence</h2>
    <p>Expand the message and select Verify SHA-256 to check that the bytes are unchanged. Then practice containment. When you return with a run, review Timeline and select Case report.</p>
    <a href="#/range">Practice containment →</a>
  </>
  if (page === 'range') return <>
    <h2>4 / 5 · Practice containment</h2>
    <p>Save a training lab and run the containment exercise. Isolate the workstation, save and repeat. Compare the paths. Under File this run in, choose your training case and select Investigate run.</p>
  </>
  if (page === 'reports' && id) return <>
    <h2>5 / 5 · Explain your decision</h2>
    <p>Record the header discrepancy and what the simulation showed. Identify what remains uncertain, save the narrative and review the export. Finishing keeps your practice records.</p>
  </>
  return <><h2>Guided case</h2><p>Open your training case to continue or <a href="#/phishing/training">return to the training message</a>.</p></>
}

export function Guide({ page, id, workspace, onSave }: ViewProps & {page: Page; id: string}) {
  if (workspace.guide !== 'active') return null
  return <section className="lesson-banner panel" aria-label="Guided case">
    <div aria-live="polite"><Directions page={page} id={id} /></div>
    {page === 'reports' && id ? <GuideAction onSave={onSave} action="finished">Finish guide</GuideAction>
      : <GuideAction onSave={onSave} action="skipped">Exit guide</GuideAction>}
  </section>
}
