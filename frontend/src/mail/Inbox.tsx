import { useRef, useState } from 'react'
import { ArrowRight, FileText, FlaskConical, LockKeyhole, MailSearch, UploadCloud, X } from 'lucide-react'
import { request } from '../api.ts'
import { Heading, Notice } from '../ui.tsx'
import { SearchInput, useSave } from '../shared.tsx'
import type { ViewProps } from '../records.ts'
import { EmailTable } from './EmailTable.tsx'
import './mail.css'
import { Inspect } from './Inspect.tsx'

// Reserved test domains and documentation IP. Only loaded into the editor on request.
const training = [
  'From: Training Desk <desk@example.test>',
  'To: Analyst <analyst@example.invalid>',
  'Reply-To: review@external.invalid',
  'Subject: [Training] Review an unusual message',
  'Received: from relay.example.test by gateway.example.invalid',
  'Authentication-Results: gateway.example.invalid; spf=fail; dkim=pass; dmarc=none',
  'MIME-Version: 1.0',
  'Content-Type: multipart/mixed; boundary="lesson"',
  '',
  '--lesson',
  'Content-Type: text/plain; charset=utf-8',
  '',
  'This is a synthetic training exercise. Verify the reply domain and reported authentication results.',
  'Compare these inert references: https://example.test/info and http://192.0.2.10/lesson',
  '',
  '--lesson',
  'Content-Type: text/plain; name="lesson.txt"',
  'Content-Disposition: attachment; filename="lesson.txt"',
  '',
  'BreachLab training fixture for review.',
  '--lesson--',
].join('\n')
const limit = 2 * 1024 * 1024

export function Inbox({ workspace, onSave, lesson }: ViewProps & { lesson?: boolean }) {
  const [mode, setMode] = useState<'file' | 'paste'>(lesson ? 'paste' : 'file')
  const [file, setFile] = useState<File>()
  const [text, setText] = useState(lesson ? training : '')
  const [problem, setProblem] = useState('')
  const [dragging, setDragging] = useState(false)
  const [search, setSearch] = useState('')
  const picker = useRef<HTMLInputElement>(null)
  const { run, saving, notice } = useSave()
  const bytes = mode === 'file' ? file?.size : new Blob([text]).size
  const tooLarge = (bytes ?? 0) > limit
  const rows = workspace.analyses.filter(row => [row.title, row.assessment, row.id].some(
    field => field.toLowerCase().includes(search.toLowerCase().trim()),
  ))

  function select(files: FileList | null) {
    setDragging(false)
    setProblem('')
    if (!files?.length) return
    if (files.length !== 1 || !files[0].name.toLowerCase().endsWith('.eml') || !files[0].size) {
      setProblem('Choose one non-empty .eml file.')
      setFile(undefined)
      return
    }
    setFile(files[0])
  }

  async function analyze() {
    const result = await request<{ id: string }>('analyses?source=' + mode, {
      method: 'POST',
      headers: {
        'Content-Type': 'message/rfc822',
        'X-Filename': mode === 'file' ? encodeURIComponent(file!.name) : '',
      },
      body: mode === 'file' ? file : text,
    })
    await onSave('Analysis stored locally.', 'phishing/' + result.id)
  }

  return <>
    <Heading title="Phishing analysis" description="Review a raw email locally without opening links or attachments." />
    <section className="panel import">
      <div className="import-head">
        <div className="switch">
          <button aria-pressed={mode === 'file'} onClick={() => setMode('file')}><UploadCloud size={16}/>Upload file</button>
          <button aria-pressed={mode === 'paste'} onClick={() => setMode('paste')}><FileText size={16}/>Paste email</button>
        </div>
        <button className="sample" disabled={saving || Boolean(text && text !== training)} onClick={() => {
          setText(training)
          setMode('paste')
        }}><FlaskConical size={15} />Load training email</button>
      </div>
      {mode === 'file' ? <>
        <input type="file" ref={picker} hidden accept=".eml,message/rfc822" onChange={e => {
          select(e.target.files)
          e.target.value = ''
        }} />
        <button className={'drop' + (dragging ? ' dragging' : '')}
          onClick={() => picker.current?.click()} onDragOver={e => { e.preventDefault(); setDragging(true) }}
          onDragLeave={() => setDragging(false)} onDrop={e => { e.preventDefault(); select(e.dataTransfer.files) }}>
          <span><MailSearch size={28} /></span>
          <strong>{file?.name ?? 'Drop an .eml file here'}</strong>
          <span>{file ? file.size.toLocaleString() + ' bytes · Click to replace' : 'or click to browse · Up to 2 MiB'}</span>
        </button>
        {problem && <Notice error>{problem}</Notice>}
      </> : <>
        <div className="paste">
          <label>Raw message with headers
            <textarea spellCheck={false} rows={10} className="mono" value={text} onChange={e => setText(e.target.value)}
              placeholder={'From: ...\nTo: ...\nSubject: ...\n\nMessage body'} />
          </label>
          {text && <button aria-label="Clear pasted message" onClick={() => setText('')}><X size={16}/>Clear</button>}
        </div>
        <p>Pasted text is stored as UTF-8 with browser line endings. Upload the original file to preserve its exact bytes.</p>
      </>}
      {tooLarge && <Notice error>The message exceeds 2 MiB. Choose a smaller message.</Notice>}
      {notice}
      <div className="submit">
        <p><LockKeyhole size={15} /> {workspace.protected ? 'Originals are encrypted. Results remain readable in local SQLite.' : 'Messages and results are saved in local, unencrypted SQLite.'}</p>
        <button className="btn primary" disabled={saving || !bytes || tooLarge} onClick={() => void run(analyze)}>
          {saving ? 'Analyzing…' : 'Analyze email'}<ArrowRight size={16} />
        </button>
      </div>
    </section>
    <Inspect enabled={workspace.reputation} workspace={workspace} onSave={onSave}/>
    {workspace.analyses.length > 0 && <section className="panel">
      <div className="panel-head"><h2>Saved analyses</h2>
        <SearchInput placeholder="Search by subject, assessment or ID" value={search} onChange={setSearch} />
      </div>
      <EmailTable items={rows} prefs={workspace.preferences} />
    </section>}
  </>
}
