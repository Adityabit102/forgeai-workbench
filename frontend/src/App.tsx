import { useCallback, useEffect, useRef, useState } from 'react'
import { Sign } from './Marks'
import { api, type Demo, type Run, type Workspace } from './api'
import { BuildForm, type Draft, emptyDraft } from './BuildForm'
import { Archive, RunView, Sandbox, StatusTag } from './RunView'
import { EvidenceSheet, WorkflowPreview } from './Workflow'
import { ReviewOpening } from './ReviewOpening'
import { bindPointerDepth } from './WorkbenchDepth'

type Route = { page: 'build' | 'history' | 'run' | 'sandbox' | 'guide'; id: string }

function readRoute(): Route {
  const [page, id = ''] = window.location.hash.slice(2).split('/')
  if (page === 'history' || page === 'run' || page === 'sandbox' || page === 'guide') return { page, id }
  return { page: 'build', id: '' }
}

export const navigate = (page: Route['page'], id?: string) => {
  window.location.hash = `/${page}${id ? `/${id}` : ''}`
}

const navigation = [
  { key: 'build', label: 'Build agent' },
  { key: 'history', label: 'Run history' },
  { key: 'sandbox', label: 'Agent sandbox' },
  { key: 'guide', label: 'Workbench guide' },
] as const

export function App({ entering }: { entering: boolean }) {
  const [route, setRoute] = useState<Route>(readRoute)
  const [workspace, setWorkspace] = useState<Workspace | null>(null)
  const [runs, setRuns] = useState<Run[]>([])
  const [workspaceError, setWorkspaceError] = useState('')
  const [runsError, setRunsError] = useState('')
  const [draft, setDraft] = useState<Draft>(emptyDraft)
  const [menu, setMenu] = useState(false)
  const [highlightedStage, setHighlightedStage] = useState<number>()
  const [opening, setOpening] = useState(entering)
  const shell = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!opening && shell.current) return bindPointerDepth(shell.current)
  }, [opening])

  const refreshRuns = useCallback(async () => {
    try { setRuns(await api<Run[]>('/runs')); setRunsError('') }
    catch (error) { setRunsError((error as Error).message) }
  }, [])
  const refreshWorkspace = useCallback(async () => {
    try { setWorkspace(await api<Workspace>('/workspace')); setWorkspaceError('') }
    catch (error) { setWorkspaceError((error as Error).message) }
  }, [])
  useEffect(() => {
    const startup = Promise.all([refreshWorkspace(), refreshRuns()])
    const interval = window.setInterval(refreshWorkspace, 15000)
    if (!entering) return () => window.clearInterval(interval)

    const started = performance.now()
    const minimum = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 520
    let cancelled = false
    let revealTimer: number | undefined
    const reveal = () => {
      cancelled = true
      window.clearTimeout(fallback)
      window.clearTimeout(revealTimer)
      const address = new URL(window.location.href)
      address.searchParams.delete('opening')
      window.history.replaceState(window.history.state, '', address)
      setOpening(false)
    }
    const fallback = window.setTimeout(reveal, 6500)
    void startup.then(() => {
      if (!cancelled) revealTimer = window.setTimeout(reveal, Math.max(0, minimum - (performance.now() - started)))
    })
    return () => {
      cancelled = true
      window.clearTimeout(fallback)
      window.clearTimeout(revealTimer)
      window.clearInterval(interval)
    }
  }, [entering, refreshRuns, refreshWorkspace])
  useEffect(() => {
    const changed = () => { setRoute(readRoute()); setMenu(false); window.scrollTo({ top: 0 }) }
    window.addEventListener('hashchange', changed)
    return () => window.removeEventListener('hashchange', changed)
  }, [])
  useEffect(() => {
    if (route.page !== 'build') void refreshRuns()
  }, [route.page, refreshRuns])
  useEffect(() => {
    const close = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMenu(false)
      if ((event.metaKey || event.ctrlKey) && event.shiftKey && event.key.toLowerCase() === 'b') {
        event.preventDefault()
        navigate('build')
      }
    }
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [])

  const loadDemo = (demo: Demo) => {
    setDraft({ ...emptyDraft, brief: demo.brief, demo })
    navigate('build')
    window.setTimeout(() => document.getElementById('agent-brief')?.focus(), 0)
  }
  const groq = workspace?.provider === 'groq'
  const providerName = groq ? 'Groq' : 'Ollama'
  const currentRun = runs.find(run => run.id === route.id)
  const recordedRuns = runs.filter(run => run.id === run.demo)
  const recentRuns = runs.filter(run => run.id !== run.demo).slice(0, 3)
  const pageTitle = { build: 'Build agent', history: 'Run history', run: 'Run details', sandbox: 'Agent sandbox', guide: 'Workbench guide' }[route.page]

  if (opening) return <ReviewOpening phase="workbench" />

  return (
    <div className="shell" ref={shell}>
      <a className="skip" href="#main-content" onClick={event => { event.preventDefault(); document.getElementById('main-content')?.focus() }}>Skip to workspace</a>
      {menu && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setMenu(false)} />}
      <aside className={`sidebar ${menu ? 'sidebar-open' : ''}`}>
        <a href="#/build" className="brand" aria-label="ForgeAI home" onClick={() => setMenu(false)}>
          <img src="/forge-mark.svg" alt="" width="36" height="36" />
          <span>Forge<span className="brand-ai">AI</span><small>AGENT WORKBENCH</small></span>
        </a>
        <button type="button" className="icon-button mobile-close" aria-label="Close navigation" onClick={() => setMenu(false)}><Sign name="close" /></button>
        <nav aria-label="Main navigation">
          <p className="side-label">WORKSPACE</p>
          {navigation.map(({ key, label }) => {
            const active = route.page === key || (key === 'history' && route.page === 'run')
            return <a href={`#/${key}`} className={active ? 'nav-link active' : 'nav-link'} aria-current={active ? 'page' : undefined} onClick={() => setMenu(false)} key={key}>
              <span>{label}</span>{active && <span className="nav-arrow"><Sign name="next" /></span>}
            </a>
          })}
        </nav>
        <div className="sidebar-bottom">
          <div className="engine"><div><b>{groq ? 'Hosted model' : 'Local model'}</b><span>{workspace?.model ?? 'Checking model…'}</span></div><i className={`signal ${workspace?.online ? 'on' : ''}`} /></div>
        </div>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <button type="button" className="icon-button mobile-open" onClick={() => setMenu(previous => !previous)} aria-label="Open navigation" aria-expanded={menu}><Sign name="menu" /></button>
          <div className="crumb"><span>Workspace</span><Sign name="branch" /><strong>{pageTitle}</strong>{currentRun && (route.page === 'run' || route.page === 'sandbox') && <><Sign name="branch" /><span className="crumb-run">{currentRun.title}</span></>}</div>
          <span className={`connection ${workspace?.online ? 'connected' : ''}`} title={workspace?.online ? workspace.model : 'Connect the model to build and run agents'}><i className={`signal ${workspace?.online ? 'on' : ''}`} />{workspace ? (`${providerName} ${workspace.online ? 'connected' : 'offline'}`) : 'Checking model'}</span>
        </header>
        <main id="main-content" tabIndex={-1} className="content">
          {(workspaceError || runsError) && <div className="notice danger" role="alert"><Sign name="alert" /><span>{workspaceError || runsError}</span><button className="link-button" onClick={() => { void refreshWorkspace(); void refreshRuns() }}>Retry</button></div>}
          {route.page === 'build' && <div className="page-enter">
            <section className="hero">
              <EvidenceSheet active={highlightedStage ?? 0} />
              <div className="hero-content">
                <p className="eyebrow hero-label">AGENT FACTORY</p>
                <h1>Build agents <em>you can verify.</em></h1>
                <p>Start with a brief and source documents. Finish with an agent, citations, and a record of the tests it passed.</p>
                <a className="hero-action" href="#agent-brief" onClick={event => { event.preventDefault(); document.getElementById('agent-brief')?.focus() }}>Start a build <Sign name="next" /></a>
              </div>
            </section>
            <WorkflowPreview active={highlightedStage ?? 0} onStage={setHighlightedStage} />
            <div className="workbench-grid">
              <BuildForm draft={draft} setDraft={setDraft} model={workspace?.model ?? "qwen2.5:3b"} online={workspace?.online ?? false} hosted={workspace?.review_mode ?? false} groq={groq} onSubmit={id => { void refreshRuns(); navigate('run', id) }} />
              <aside className="build-rail">
                <section className="panel rail-panel">
                  <div className="rail-head"><div><h2>Run archive</h2><p>Inspect a recorded run or try its agent.</p></div></div>
                  {recordedRuns.length > 0 && <div className="recorded-runs">
                    {recordedRuns.map(run => <article className="recorded-run" key={run.id}>
                      <div className="rail-run-top"><h3>{run.title}</h3><StatusTag run={run} /></div>
                      <div className="recorded-run-scores">
                        {run.score && <span>Repair {run.score.passed}/{run.score.total}</span>}
                        {run.holdout && <span>Holdout {run.holdout.passed}/{run.holdout.total}</span>}
                      </div>
                      <div className="recorded-run-actions">
                        <a className="button compact neutral" href={`#/run/${run.id}`} aria-label={`View ${run.title} run`}>View run</a>
                        {(run.runnable ?? run.ready) && <a className="button compact primary" href={`#/sandbox/${run.id}`} aria-label={`Open ${run.title} agent`}>Open agent <Sign name="next" /></a>}
                      </div>
                    </article>)}
                  </div>}
                  {recentRuns.length > 0 && <div className="rail-runs">{recentRuns.map(run => <a key={run.id} href={`#/run/${run.id}`} className="rail-run">
                    <div className="rail-run-top"><strong>{run.title}</strong><Sign name="branch" /></div>
                    <div className="rail-run-bottom"><StatusTag run={run} />{run.score && <span className="mono">{run.score.passed}/{run.score.total} repair</span>}</div>
                  </a>)}</div>}
                  {!runs.length && <p className="small inset">Build an agent to start the archive.</p>}
                  <a className="rail-footer" href="#/history">All runs <Sign name="next" /></a>
                </section>
                <section className="panel rail-panel">
                  <div className="rail-head"><div><h2>Sample briefs</h2><p>Load fictional sources and run the factory.</p></div></div>
                  <div className="sample-list">{workspace?.demos.map(demo => <button type="button" className="sample" key={demo.id} onClick={() => loadDemo(demo)} aria-label={`Load ${demo.title} example`}>
                    <span><strong>{demo.title}</strong><small>{demo.category} · {demo.files.length} sources</small></span><span className="sample-action">Load <Sign name="next" /></span>
                  </button>)}</div>
                </section>
                <a className="shortcut" href="#/guide"><span>Build workflow and keyboard shortcuts</span><Sign name="next" /></a>
              </aside>
            </div>
          </div>}
          {route.page === 'history' && <Archive runs={runs} />}
          {route.page === 'run' && <RunView id={route.id} key={route.id} refresh={refreshRuns} />}
          {route.page === 'sandbox' && <Sandbox id={route.id} runs={runs} />}
          {route.page === 'guide' && <Guide model={workspace?.model ?? "qwen2.5:3b"} groq={groq} evidenceViewer={workspace?.evidence_viewer} />}
        </main>
      </div>
    </div>
  )
}

function Guide({ model, groq, evidenceViewer }: { model: string; groq: boolean; evidenceViewer?: boolean }) {
  return <div className="page-enter">
    <div className="page-head"><div><p className="eyebrow">WORKSPACE REFERENCE</p><h1>Workbench guide</h1><p>Build, review, and operate an agent on your own sources.</p></div><a className="button primary" href="#/build"><Sign name="add" /> New build</a></div>
    <div className="guide-grid">
      <section className="panel guide-panel"><h2>From brief to evidence</h2><ol className="guide-steps">
        <li><b>Add a brief and sources.</b> Describe who will ask questions, what the agent should cover, and what it should decline. Upload text PDFs, CSV, Markdown, or TXT.</li>
        <li><b>Check coverage.</b> ForgeAI cross-checks requested topics against the supplied text. Add sources and run again to recover excluded topics.</li>
        <li><b>Review the results.</b> Repair cases guide targeted changes. Holdout cases use separate wording and never guide repairs.</li>
        <li><b>Open the sandbox.</b> Try your own queries, inspect quoted passages, or export the build artifacts for offline use.</li>
      </ol>{evidenceViewer && <p><a href="/gradio/">Search recorded evaluation cases <Sign name="next" /></a></p>}</section>
      <section className="panel guide-panel"><h2>{groq ? 'Hosted model' : 'Start the local model'}</h2>{groq ? <p>Groq runs {model} and receives the brief and document excerpts needed for inference.</p> : <><p>Run Ollama on this machine and download the configured model.</p><pre>ollama pull {model}</pre></>}<h2>Keyboard access</h2><p><kbd>Tab</kbd> moves between controls. <kbd>Esc</kbd> closes navigation. <kbd>Ctrl / ⌘ + Shift + B</kbd> opens a build.</p><h2>Source limits</h2><p>Up to 40 files, 20 MB and 45,000 extracted words per build. Run OCR on scanned PDFs before uploading.</p></section>
    </div>
  </div>
}
