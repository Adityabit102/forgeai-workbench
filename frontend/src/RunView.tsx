import { useEffect, useRef, useState, type FormEvent, type MouseEvent } from 'react'
import { Activity, AlertCircle, Archive as ArchiveIcon, ArrowLeft, ArrowRight, ArrowUp, Check, ChevronRight, ClipboardList, Download, FileCode2, FileText, FlaskConical, Layers, LoaderCircle, MessageSquare, Plus, Search, ShieldCheck, Timer, X } from 'lucide-react'
import { StageTrack } from './Workflow'
import { api, bytes, idPath, isActive, post, runUrl, words, type CaseRecord, type Detail, type Reply, type Run, type Score } from './api'

const stateName: Record<string, string> = { queued: 'Queued', inspecting: 'Inspecting', review: 'Review needed', running: 'Running', completed: 'Complete', failed: 'Run failed', limited: 'Limited', passed: 'Passed', blocked: 'Blocked', budget: 'Budget reached' }
const modeName: Record<string, string> = { answerable: 'Answerable', refusal: 'Boundary', ambiguous: 'Ambiguous', cross_document: 'Cross-document' }
const pct = (score: Score | null) => score?.total ? Math.round(score.passed / score.total * 100) : 0
const label = (key: string) => modeName[key] ?? words(key)
const canChat = (run: Run | null) => run?.runnable ?? run?.ready ?? false

export function StatusTag({ run }: { run: Run }) {
  const key = run.status || run.state
  return <span className={`status status-${key}`}><i />{stateName[key] ?? key}</span>
}

export function Archive({ runs }: { runs: Run[] }) {
  const [filter, setFilter] = useState('all')
  const [query, setQuery] = useState('')
  const filtered = runs.filter(run => (filter === 'all' || (filter === 'demo' ? run.category : !run.category))
    && run.title.toLowerCase().includes(query.trim().toLowerCase()))
  return <div className="page-enter">
    <div className="page-head"><div><p className="eyebrow">BUILD RECORDS</p><h1>Run history</h1><p>Review scores, open the generated agent, or download the artifacts.</p></div><a href="#/build" className="button primary"><Plus size={17} /> New build</a></div>
    <div className="panel history">
      <div className="filter-bar"><label className="search"><Search size={16} /><input type="search" placeholder="Search builds" value={query} onChange={event => setQuery(event.target.value)} aria-label="Search builds" /></label>
        <select value={filter} onChange={event => setFilter(event.target.value)} aria-label="Run category"><option value="all">All runs</option><option value="local">Local builds</option><option value="demo">Sample runs</option></select></div>
      {filtered.length ? <ul className="history-list">{filtered.map(run => <li key={run.id}><a href={`#/run/${run.id}`}>
        <span className="section-icon"><ArchiveIcon size={18} /></span><span className="history-name"><b>{run.title}</b><small>{run.category ?? (run.created_at ? new Date(run.created_at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : 'Local build')}</small></span>
        <StatusTag run={run} /><span className="mono history-score">{run.score ? `${run.score.passed}/${run.score.total} repair` : '—'}</span><ChevronRight size={17} />
      </a></li>)}</ul> : <div className="empty-inline"><ArchiveIcon size={22} /><p>{runs.length ? 'No builds match these filters.' : 'Run the factory to create your first record.'}</p></div>}
    </div>
  </div>
}

export function RunView({ id, refresh }: { id: string; refresh: () => Promise<void> }) {
  const [detail, setDetail] = useState<Detail | null>(null)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)
  const [tab, setTab] = useState('Overview')
  const [exportState, setExportState] = useState<'idle' | 'loading' | 'ready' | 'failed'>('idle')
  useEffect(() => {
    let cancelled = false
    let timer = 0
    const poll = async () => {
      try {
        const current = await api<Detail>(idPath(id))
        if (cancelled) return
        setDetail(current); setError('')
        if (isActive(current.state)) timer = window.setTimeout(poll, 1000)
        else void refresh()
      } catch (reason) {
        if (!cancelled) setError((reason as Error).message)
      }
    }
    void poll()
    return () => { cancelled = true; window.clearTimeout(timer) }
  }, [id, refresh, version])
  if (error) return <div className="notice danger" role="alert"><AlertCircle size={19} />{error}<button className="link-button" onClick={() => setVersion(previous => previous + 1)}>Retry</button><a href="#/history">Run history</a></div>
  if (!detail) return <div className="empty-inline" aria-live="polite"><LoaderCircle className="spin" size={22} /> Loading run…</div>
  const downloadArchive = async (event: MouseEvent<HTMLAnchorElement>) => {
    event.preventDefault()
    if (exportState === 'loading') return
    setExportState('loading')
    try {
      const response = await fetch(event.currentTarget.href)
      if (!response.ok) throw new Error('Archive request failed')
      const archive = await response.blob()
      if (archive.type !== 'application/zip' || !archive.size) throw new Error('Invalid archive')
      const objectUrl = URL.createObjectURL(archive)
      const link = document.createElement('a')
      link.href = objectUrl
      link.download = `forgeai-${id}.zip`
      document.body.append(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 30_000)
      setExportState('ready')
    } catch {
      setExportState('failed')
    }
  }
  return <div className="page-enter">
    <a href="#/history" className="back-link"><ArrowLeft size={15} /> Run history</a>
    <div className="page-head run-head"><div><div className="run-eyebrow"><p className="eyebrow">{detail.category ? 'RECORDED DEMONSTRATION' : `RUN ${detail.id.toUpperCase()}`}</p><StatusTag run={detail} /></div><h1>{detail.title}</h1><p>{detail.requirements?.scope ?? 'Inspecting the requested scope and source documents.'}</p></div>
      {detail.ready && <div className="head-actions"><a className="button neutral" href={runUrl(id, 'archive')} download onClick={downloadArchive} aria-disabled={exportState === 'loading'}><Download size={16} /> {exportState === 'loading' ? 'Preparing ZIP…' : 'Export'}</a>{canChat(detail) && <a className="button primary" href={`#/sandbox/${id}`}><FlaskConical size={17} /> Open agent</a>}</div>}
    </div>
    {exportState === 'ready' && <p className="field-help" role="status">ZIP prepared. Check your browser’s downloads.</p>}
    {exportState === 'failed' && <p className="notice danger" role="alert">The ZIP could not be prepared. Try Export again.</p>}
    {detail.ready && !canChat(detail) && <div className="notice warning"><AlertCircle size={16} /> This run was recorded with {detail.definition?.model}. Start a new build to chat with an agent on this host. <a href="#/build">Build agent</a></div>}
    {detail.state === 'failed' && <div className="notice danger" role="alert"><AlertCircle size={20} />{detail.error || 'This build ended before results could be generated.'} <a href="#/build">Start a new build</a></div>}
    {(isActive(detail.state) || detail.state === 'review' || (detail.state === 'completed' && detail.holdout)) && <ProgressView detail={detail} />}
    {detail.state === 'review' && detail.requirements && <Checkpoint detail={detail} onApprove={() => { setDetail({ ...detail, state: 'queued' }); setVersion(previous => previous + 1) }} />}
    {(detail.ready || !!detail.cases.length) && <>
      <nav className="tabbar" aria-label="Run evidence">{['Overview', 'Evaluations', 'Artifacts'].map(name => <button key={name} type="button" aria-pressed={tab === name} className={tab === name ? 'selected' : ''} onClick={() => setTab(name)}>{name}{name === 'Evaluations' && detail.cases.length > 0 && <span>{detail.cases.length}</span>}</button>)}</nav>
      <div className="tab-body" key={tab}>
        {tab === 'Overview' && <Overview detail={detail} />}
        {tab === 'Evaluations' && <Evaluations detail={detail} />}
        {tab === 'Artifacts' && <Artifacts detail={detail} />}
      </div>
    </>}
  </div>
}

function ProgressView({ detail }: { detail: Detail }) {
  const event = detail.progress
  const stage = event?.stage ?? 'intake'
  const paused = detail.state === 'review'
  const complete = detail.state === 'completed'
  const active = stage.startsWith('holdout') || stage === 'complete' ? 3
    : stage === 'evaluations' || stage.startsWith('repair') ? 2 : stage === 'definition' ? 1 : 0
  const heading = complete ? 'Build pipeline complete' : paused ? 'Review the intake' : event?.message ?? 'Waiting for a model slot'
  const description = complete ? 'The results and the retained agent are ready to inspect.'
    : paused ? 'Confirm the grounded scope below to continue.'
      : event?.total ? `${event.passed ?? 0} passed so far in this round` : 'Each stage records its evidence as it completes.'
  return <section className="live-process" aria-label="Build progress">
    <div className="live-process-head">
      <div><h2>{heading}</h2><p aria-live="polite">{description}</p></div>
      <span className="live-process-badge">{complete ? '4 / 4 complete' : paused ? 'Paused' : `Stage ${active + 1} / 4`}</span>
    </div>
    <StageTrack active={active} complete={complete} paused={paused} />
    {!complete && !!event?.total && <progress value={event.completed} max={event.total} aria-label="Evaluation cases scored" />}
  </section>
}

function Checkpoint({ detail, onApprove }: { detail: Detail; onApprove: () => void }) {
  const requirement = detail.requirements!
  const [scope, setScope] = useState(requirement.scope)
  const [audience, setAudience] = useState(requirement.audience)
  const [tone, setTone] = useState(requirement.tone)
  const [answers, setAnswers] = useState<string[]>(requirement.questions.map(() => ''))
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const approve = async (event: FormEvent) => {
    event.preventDefault(); setLoading(true); setError('')
    try { await api(`${idPath(detail.id)}/continue`, post({ scope, audience, tone, answers })); onApprove() }
    catch (reason) { setError((reason as Error).message) }
    finally { setLoading(false) }
  }
  return <form className="panel checkpoint" onSubmit={approve}>
    <div className="panel-head"><span className="section-icon"><ClipboardList size={20} /></span><div><h2>Review requirements</h2><p>Clarify the brief and approve the scope before the factory compiles the agent.</p></div></div>
    <div className="guide-panel checkpoint-fields"><label>Scope<textarea rows={3} required maxLength={700} value={scope} onChange={event => setScope(event.target.value)} /></label>
      <div className="checkpoint-pair"><label>Audience<input value={audience} required maxLength={160} onChange={event => setAudience(event.target.value)} /></label><label>Tone<input value={tone} required maxLength={160} onChange={event => setTone(event.target.value)} /></label></div>
      {requirement.gaps.length > 0 && <div className="notice warning"><AlertCircle size={18} /> Excluded by intake · {requirement.gaps.join(', ')}</div>}
      {requirement.questions.map((question, index) => <label key={question}>{question}<input placeholder="Optional answer" maxLength={500} value={answers[index]} onChange={event => setAnswers(previous => previous.map((answer, row) => row === index ? event.target.value : answer))} /></label>)}
      {error && <p className="notice danger" role="alert">{error}</p>}
    </div>
    <div className="form-footer"><a href="#/history" className="back-link">Review later</a><button className="button primary" disabled={loading}>{loading ? 'Approving…' : 'Approve and build'} <ArrowRight size={17} /></button></div>
  </form>
}

function Overview({ detail }: { detail: Detail }) {
  const report = detail.report
  const requirement = detail.requirements
  const first = detail.scorecards.find(row => row.iteration === 0 && row.split === 'repair')
  const delta = (detail.score?.passed ?? 0) - (first?.passed ?? 0)
  return <>
    <div className="metrics">
      <Metric name="Retained repair score" score={detail.score} note={delta > 0 ? `+${delta} cases since baseline` : 'Compared with the baseline'} />
      <Metric name="Held-out checks" score={detail.holdout} note="Kept out of the repair loop" />
      <div className="panel metric"><p><Layers size={15} /> Repair attempts</p><strong>{detail.changes.length}{detail.settings && <small> / {detail.settings.iterations} max</small>}</strong><span>{detail.changes.filter(row => row.accepted).length} accepted</span></div>
      <div className="panel metric"><p><Timer size={15} /> Model time</p><strong>{report ? `${Math.round(report.budget.seconds)}s` : '—'}</strong><span>{report ? `${report.budget.calls} model calls` : 'Timing appears when complete'}</span></div>
    </div>
    {requirement && <div className="overview-grid">
      <section className="panel guide-panel"><div className="sub-heading"><ShieldCheck size={21} /><h2>Coverage &amp; tools</h2></div>
        <p><b>Audience</b> · {requirement.audience} <br /><b>Tone</b> · {requirement.tone}</p>
        <div className="pills">{requirement.must_answer.map(topic => <span key={topic.name}>{topic.name}</span>)}{!requirement.must_answer.length && <span>No verified document topics</span>}</div>
        {requirement.gaps.length > 0 && <div className="notice warning"><AlertCircle size={16} /><span><strong>Excluded by intake</strong><br />{requirement.gaps.join(', ')}</span></div>}
        <div className="section-foot"><b>Enabled tools</b><span>{(detail.definition?.tools ?? requirement.requested_tools).map(words).join(', ') || 'None'}</span></div>
      </section>
      <section className="panel guide-panel"><div className="sub-heading"><Activity size={21} /><h2>Repair history</h2></div>
        <div className="score-rows">{detail.scorecards.filter(card => card.split === 'repair').map(card => <div className="score-row" key={card.iteration}><span>{card.iteration === 0 ? 'Baseline' : `Repair ${card.iteration}`}</span><progress value={card.passed} max={Math.max(card.total, 1)} aria-label={`Iteration ${card.iteration} pass rate`} /><b className="mono">{card.passed}/{card.total}</b>{report?.selected_iteration === card.iteration && <Check size={15} aria-label="Retained" />}</div>)}</div>
        {detail.changes.map(change => <details className="change" key={change.iteration}><summary>Attempt {change.iteration} · {change.accepted ? 'Accepted' : change.after === null ? 'Incomplete' : 'Reverted'}</summary><div><p>{change.why} · {change.before} → {change.after ?? '—'} of {change.total}</p><ul>{change.changes.map(item => <li key={item}>{item}</li>)}</ul><small>Cases · {change.case_ids.join(', ')}</small></div></details>)}
        {report && <p className="field-help">{report.stop_reason}</p>}
      </section>
    </div>}
    {report && <section className="panel guide-panel failures"><div className="sub-heading"><ClipboardList size={21} /><h2>What still fails</h2></div>
      {report.remaining.length > 0 ? <ul>{report.remaining.map(issue => <li key={issue.case_id}><span className="mono">{issue.case_id}</span><div><b>{issue.question}</b><p>{words(issue.category)} · {issue.reason}</p></div></li>)}</ul> : <p>No failed cases in the completed rounds for the retained definition.</p>}
      <details className="change"><summary>How to interpret these scores</summary><ul>{report.notes.map(note => <li key={note}>{note}</li>)}</ul></details>
    </section>}
  </>
}

function Metric({ name, score, note }: { name: string; score: Score | null; note: string }) {
  return <div className="panel metric"><p><Activity size={15} />{name}</p><strong>{score?.total ? `${pct(score)}%` : '—'}{score?.total ? <small> {score.passed}/{score.total}</small> : null}</strong><span>{note}</span></div>
}

function Evaluations({ detail }: { detail: Detail }) {
  const [kind, setKind] = useState('all')
  const [split, setSplit] = useState('all')
  const [outcome, setOutcome] = useState('all')
  const cases = detail.cases.filter(row => (kind === 'all' || row.case.kind === kind)
    && (split === 'all' || row.case.split === split)
    && (outcome === 'all' || (row.result && (outcome === 'passed' ? row.result.passed : !row.result.passed))))
  return <section className="panel evidence-panel">
    <div className="filter-bar"><strong>{cases.length} of {detail.cases.length} cases</strong><div className="eval-filters">
      <select aria-label="Evaluation category" value={kind} onChange={event => setKind(event.target.value)}><option value="all">All categories</option>{Object.keys(modeName).map(option => <option value={option} key={option}>{label(option)}</option>)}</select>
      <select aria-label="Evaluation split" value={split} onChange={event => setSplit(event.target.value)}><option value="all">All splits</option><option value="repair">Repair</option><option value="holdout">Holdout</option></select>
      <select aria-label="Evaluation outcome" value={outcome} onChange={event => setOutcome(event.target.value)}><option value="all">All outcomes</option><option value="passed">Passed</option><option value="failed">Failed</option></select>
    </div></div>
    {cases.length ? cases.map(row => <EvaluationRow row={row} key={row.case.id} />) : <p className="empty-inline">No cases match these filters.</p>}
  </section>
}

function EvaluationRow({ row }: { row: CaseRecord }) {
  const { case: item, result } = row
  return <details className="evaluation-row">
    <summary><span className="mono eval-id">{item.id}</span><span><b>{item.question}</b><small>{label(item.kind)} · {item.split}</small></span><span className={`case-result ${result ? result.passed ? 'pass' : 'fail' : ''}`}>{result ? result.passed ? <><Check size={15} /> Passed</> : <><X size={15} /> Failed</> : 'Pending'}</span><ChevronRight size={16} /></summary>
    <div className="evaluation-body"><p><strong>Expected</strong> · {item.expected} &nbsp; <strong>Generated by</strong> · {item.generated_by}</p>
      {result && <p><strong>Judge</strong> · {result.reason} <span className="judgement">Grounded {result.grounded ? 'yes' : 'no'} · Correct {result.correct ? 'yes' : 'no'} · Status {result.refusal_ok ? 'matched' : 'mismatch'}</span></p>}
      {item.facts.map(fact => <blockquote key={fact.quote}><span>{fact.document} · {fact.locator}</span>{fact.quote}</blockquote>)}
    </div>
  </details>
}

function Artifacts({ detail }: { detail: Detail }) {
  return <div className="overview-grid artifacts"><section className="panel guide-panel"><div className="sub-heading"><FileCode2 size={20} /><h2>Build artifacts</h2></div>
    {detail.artifacts.map(item => <a className="artifact-row" href={runUrl(detail.id, `artifacts/${item.file}`)} key={item.file}><FileText size={17} /><span><b>{item.label}</b><small>{item.file} · {bytes(item.size)}</small></span><Download size={16} /></a>)}
  </section><section className="panel guide-panel"><div className="sub-heading"><Layers size={20} /><h2>Agent definition</h2></div>
    {detail.definition && <><p>{detail.definition.model} · Retrieves up to {detail.definition.retrieval.top_k} passages</p><pre className="prompt-preview">{detail.definition.system_prompt}</pre></>}
    <h3>Source inventory</h3><ul className="plain-files">{detail.files.map(file => <li key={file.name}><FileText size={15} />{file.name}<small>{bytes(file.size)}</small></li>)}</ul>
  </section></div>
}

type Turn = { id: number; question: string; reply?: Reply; error?: string }
export function Sandbox({ id, runs }: { id: string; runs: Run[] }) {
  const current = id || runs.find(canChat)?.id || ''
  return <SandboxAgent key={current} id={current} runs={runs} />
}

function SandboxAgent({ id, runs }: { id: string; runs: Run[] }) {
  const [detail, setDetail] = useState<Detail | null>(null)
  const [turns, setTurns] = useState<Turn[]>([])
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const nextTurn = useRef(0)
  const end = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (!id) return
    let alive = true
    api<Detail>(idPath(id)).then(value => { if (alive) setDetail(value) }).catch(reason => { if (alive) setError((reason as Error).message) })
    return () => { alive = false }
  }, [id])
  useEffect(() => {
    if (turns.length) end.current?.scrollIntoView({ behavior: 'auto', block: 'nearest' })
  }, [turns])

  const send = async (value: string, retryId?: number) => {
    const asked = value.trim()
    if (!asked || !canChat(detail) || busy) return
    setBusy(true)
    if (retryId === undefined) setQuestion('')
    const turn = { id: retryId ?? ++nextTurn.current, question: asked }
    setTurns(previous => retryId === undefined ? [...previous, turn] : previous.map(row => row.id === retryId ? turn : row))
    let updated: Turn
    try { updated = { ...turn, reply: await api<Reply>(`${idPath(id)}/chat`, post({ question: asked })) } }
    catch (reason) { updated = { ...turn, error: (reason as Error).message } }
    setTurns(previous => previous.map(row => row.id === turn.id ? updated : row))
    setBusy(false)
    window.setTimeout(() => input.current?.focus(), 0)
  }

  const suggestions = detail && canChat(detail) ? detail.cases.filter(row => row.case.kind === 'answerable' && row.result?.passed).slice(0, 2).map(row => row.case.question) : []
  const tools = detail && canChat(detail) ? detail.definition?.tools ?? [] : []
  return <div className="page-enter">
    <div className="page-head"><div><p className="eyebrow">AGENT RUNTIME</p><h1>Agent sandbox</h1><p>Ask a generated agent a question and check the passages it uses.</p></div>{canChat(detail) && <a className="button neutral" href={`#/run/${id}`}><FileText size={16} /> View run</a>}</div>
    {error && <p className="notice danger" role="alert">{error}</p>}
    <section className="panel sandbox">
      <div className="panel-head sandbox-head"><span className="section-icon"><FlaskConical size={19} /></span><div><h2>{detail?.title ?? 'Select a generated agent'}</h2><p>{detail?.definition?.model ?? 'Choose a compiled run from the menu.'}</p></div>
        <select aria-label="Select generated agent" value={id} onChange={event => { window.location.hash = `/sandbox/${event.target.value}` }}>
          {!id && <option value="">Select an agent</option>}
          {id && !runs.some(run => run.id === id && canChat(run)) && <option value={id}>{detail?.title ?? id}</option>}
          {runs.filter(canChat).map(run => <option key={run.id} value={run.id}>{run.title}</option>)}
        </select>
      </div>
      <div className="chat-area" aria-label="Conversation" aria-live="polite">
        {!turns.length && <div className="chat-empty"><span className="section-icon"><MessageSquare size={25} /></span><h3>{canChat(detail) ? 'Start with a question' : 'No agent loaded'}</h3><p>{canChat(detail) ? 'Answers carry exact source passages when the documents support them.' : 'Build an agent first, or choose a recorded run.'}</p>
          {!canChat(detail) && <a className="button neutral" href="#/build"><Plus size={16} /> New build</a>}
          <div className="suggestions">{suggestions.map(item => <button className="suggestion" type="button" key={item} onClick={() => void send(item)}>{item} <ArrowRight size={15} /></button>)}</div>
        </div>}
        {turns.map(turn => <article className="turn" key={turn.id}><div className="bubble user-bubble">{turn.question}</div>
          {turn.reply ? <div className="bubble agent-bubble"><div className="chat-response-label">{turn.reply.status === 'refusal' ? 'Declined' : turn.reply.status === 'clarify' ? 'Clarification' : turn.reply.tool ? words(turn.reply.tool) : 'Source-grounded answer'}</div>
            <p>{turn.reply.answer}</p>
            {!!turn.reply.citations.length && <div className="citations">{turn.reply.citations.map(cite => <details key={cite.source_id}><summary><FileText size={15} /> {cite.document} <span>{cite.locator}</span><ChevronRight size={14} /></summary><blockquote>{cite.quote}</blockquote></details>)}</div>}
          </div> : turn.error ? <div className="notice danger" role="alert"><span>{turn.error}</span><button className="link-button" type="button" disabled={busy} onClick={() => void send(turn.question, turn.id)}>Retry</button></div> : <div className="bubble agent-bubble"><LoaderCircle size={17} className="spin" /> Checking sources…</div>}
        </article>)}
        <div ref={end} />
      </div>
      <form className="chat-compose" onSubmit={event => { event.preventDefault(); void send(question) }}>
        {tools.length > 0 && <div className="tool-shortcuts">{tools.map(tool => {
          const patterns: Record<string, string> = { csv_lookup: '/lookup ', calculator: '/calc ', current_date: '/date', weather: '/weather ' }
          return <button type="button" disabled={busy} key={tool} onClick={() => { setQuestion(patterns[tool] ?? ''); input.current?.focus() }}>{words(tool)}</button>
        })}</div>}
        <div><input ref={input} aria-label="Ask a question" placeholder="Ask a question about the sources…" maxLength={1200} value={question} onChange={event => setQuestion(event.target.value)} disabled={!canChat(detail)} /><button className="button primary" type="submit" disabled={busy || !question.trim() || !canChat(detail)} aria-label="Send question"><ArrowUp size={20} /></button></div>
      </form>
    </section>
  </div>
}
