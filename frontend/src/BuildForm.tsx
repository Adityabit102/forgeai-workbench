import { useRef, useState, type FormEvent } from 'react'
import { ArrowRight, ChevronDown, FileText, FolderOpen, Layers, ListFilter, LoaderCircle, ShieldCheck, UploadCloud, X } from 'lucide-react'
import { api, bytes, type Demo } from './api'

export type Draft = { brief: string; files: File[]; demo: Demo | null; checkpoint: boolean; iterations: number; seconds: number; tokens: number }
export const emptyDraft: Draft = { brief: '', files: [], demo: null, checkpoint: false, iterations: 3, seconds: 600, tokens: 180000 }
const accepted = /\.(pdf|csv|md|markdown|txt)$/i
const filename = (file: File) => file.webkitRelativePath || file.name

export function BuildForm({ draft, setDraft, model, online, hosted, groq, onSubmit }: {
  draft: Draft; setDraft: (draft: Draft) => void; model: string; online: boolean; hosted: boolean; groq: boolean; onSubmit: (id: string) => void
}) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [dragging, setDragging] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  const folderInput = useRef<HTMLInputElement>(null)
  const files = [...(draft.demo?.files ?? []), ...draft.files.map(file => ({ name: filename(file), size: file.size }))]
  const update = (change: Partial<Draft>) => setDraft({ ...draft, ...change })

  const append = (incoming: FileList | null) => {
    const supplied = Array.from(incoming ?? [])
    const supported = supplied.filter(row => accepted.test(row.name) && !filename(row).split('/').some(part => part.startsWith('.')))
    const unique = new Map(draft.files.map(file => [filename(file).toLowerCase(), file]))
    const demoNames = new Set(draft.demo?.files.map(file => file.name.toLowerCase()))
    for (const file of supported) {
      const name = filename(file).toLowerCase()
      if (!demoNames.has(name)) unique.set(name, file)
    }
    const sizes = [...unique.values(), ...(draft.demo?.files ?? [])]
    if (sizes.length > 40 || sizes.reduce((sum, file) => sum + file.size, 0) > 20_000_000) {
      setError('Use at most 40 files and 20 MB of sources.'); return
    }
    if (supplied.length !== supported.length) setError('Some files were skipped. Use PDF, CSV, Markdown or TXT.')
    else setError('')
    update({ files: [...unique.values()] })
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (busy) return
    if (draft.brief.trim().length < 15) { setError('Describe your agent in at least 15 characters.'); return }
    if (!files.length) { setError('Add at least one source document.'); return }
    if (!online) { setError(groq ? 'The hosted Groq model is offline. Try again after the server reconnects.' : `Start Ollama and pull ${model} to run the factory.`); return }
    setError(''); setBusy(true)
    const data = new FormData()
    data.set('brief', draft.brief.trim())
    data.set('checkpoint', String(draft.checkpoint))
    data.set('iterations', String(draft.iterations))
    data.set('seconds', String(draft.seconds))
    data.set('tokens', String(draft.tokens))
    if (draft.demo) data.set('demo', draft.demo.id)
    for (const file of draft.files) data.append('files', file, filename(file))
    try { onSubmit((await api<{ id: string }>('/runs', { method: 'POST', body: data })).id) }
    catch (reason) { setError((reason as Error).message) }
    finally { setBusy(false) }
  }

  return <form className="panel build-form" onSubmit={submit}>
    <div className="panel-head"><span className="section-icon"><Layers size={19} /></span><div><h2>New agent build</h2><p>Define the job and give the factory the material to work with.</p></div></div>
    <div className="form-content">
      <div className="field-title"><label htmlFor="agent-brief">Agent brief</label><span className="mono muted">{draft.brief.length.toLocaleString()} / 3,000</span></div>
      <textarea id="agent-brief" maxLength={3000} rows={4} value={draft.brief} onChange={event => update({ brief: event.target.value })}
        placeholder="Build an assistant for shore staff that answers questions about leave and hybrid work. Use plain English and refer to our written policies." aria-describedby="brief-help" />
      <p className="field-help" id="brief-help">Describe the audience, topics to cover, and when the agent should decline.</p>
      <div className="field-title source-title"><span id="sources-label">Source documents</span>{files.length > 0 && <span className="mono muted">{files.length} {files.length === 1 ? 'FILE' : 'FILES'}</span>}</div>
      <div className={`drop-zone ${dragging ? 'dragging' : ''}`} onDragOver={event => { event.preventDefault(); setDragging(true) }} onDragLeave={() => setDragging(false)} onDrop={event => { event.preventDefault(); setDragging(false); append(event.dataTransfer.files) }} role="group" aria-labelledby="sources-label">
        <div className="upload-icon"><UploadCloud size={21} /></div>
        <div className="upload-copy"><strong>Drop source files here</strong><small>PDF, CSV, Markdown or TXT · up to 20 MB</small></div>
        <div className="upload-controls">
          <button className="button compact neutral" type="button" onClick={() => fileInput.current?.click()}>Browse files</button>
          <button className="icon-button folder-button" type="button" aria-label="Browse folder" title="Browse folder" onClick={() => folderInput.current?.click()}><FolderOpen size={17} /></button>
        </div>
      </div>
      <input ref={fileInput} type="file" accept=".pdf,.csv,.md,.markdown,.txt" multiple hidden onChange={event => { append(event.target.files); event.target.value = '' }} />
      <input ref={folderInput} type="file" multiple hidden {...{ webkitdirectory: '' }} onChange={event => { append(event.target.files); event.target.value = '' }} />
      {files.length > 0 && <ul className="file-list">
        {draft.demo && <li className="demo-file-group"><span>{draft.demo.title} sources</span><button type="button" className="icon-button" aria-label="Remove sample sources" title="Remove sample sources" onClick={() => update({ demo: null })}><X size={16} /></button></li>}
        {files.map((file, index) => {
          const fromDemo = index < (draft.demo?.files.length ?? 0)
          return <li key={file.name}><FileText size={15} /><span className="file-name" title={file.name}>{file.name}</span><small className="mono">{bytes(file.size)}</small>{!fromDemo && <button type="button" className="icon-button" title="Remove source" aria-label={`Remove ${file.name}`} onClick={() => update({ files: draft.files.filter(row => filename(row) !== file.name) })}><X size={15} /></button>}</li>
        })}
      </ul>}
      <details className="build-options">
        <summary><ListFilter size={17} /><span>Build options</span><ChevronDown size={16} /></summary>
        <div className="settings">
          <label className="check-line"><input type="checkbox" checked={draft.checkpoint} onChange={event => update({ checkpoint: event.target.checked })} /><span><b>Review requirements before building</b><small>Answer intake questions and approve the grounded scope.</small></span></label>
          <div className="setting-fields">
            <label>Repair attempts<select value={draft.iterations} onChange={event => update({ iterations: Number(event.target.value) })}>{[0, 1, 2, 3].map(item => <option key={item}>{item}</option>)}</select></label>
            <label>Time limit (seconds)<input type="number" min={1} max={1800} value={draft.seconds} onChange={event => update({ seconds: Number(event.target.value) })} required /></label>
            <label>Token budget<input type="number" min={500} max={500000} value={draft.tokens} onChange={event => update({ tokens: Number(event.target.value) })} required /></label>
          </div>
        </div>
      </details>
      {error && <p className="notice danger" role="alert">{error}</p>}
    </div>
    <div className="form-footer">
      <span className="local-note"><ShieldCheck size={16} /> {groq ? 'Groq receives the brief and relevant source excerpts.' : hosted ? 'Sources are processed on the review host.' : 'Sources stay on this machine.'}</span>
      <button className="button primary" type="submit" disabled={busy}>{busy ? <><LoaderCircle size={16} className="spin" /> Starting…</> : <>{draft.checkpoint ? 'Start intake' : 'Run factory'} <ArrowRight size={17} /></>}</button>
    </div>
  </form>
}
