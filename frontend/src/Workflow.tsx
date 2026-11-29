import { ArrowRight, Check, ClipboardList, Fingerprint, Layers3, ScanLine, ShieldCheck } from 'lucide-react'

export const buildStages = [
  { title: 'Intake', summary: 'Read the brief against the source material. Flag requests that the documents cannot support.', icon: ClipboardList, shape: 'intake' },
  { title: 'Compile', summary: 'Turn the approved scope into an agent definition with retrieval rules and allowed tools.', icon: Layers3, shape: 'compile' },
  { title: 'Evaluate & repair', summary: 'Score document-backed cases and retain a repair only when the evidence justifies it.', icon: ScanLine, shape: 'evaluate' },
  { title: 'Holdout', summary: 'Run unseen questions against the retained agent and record the remaining gaps.', icon: ShieldCheck, shape: 'holdout' },
] as const

export function EvidenceStack({ focus }: { focus?: number }) {
  return <div className="evidence-visual" aria-hidden="true">
    <div className="evidence-grid" />
    <div className="stack-scene">
      <div className="stack-angle" data-focus={focus !== undefined}>
        {buildStages.map(({ shape, icon: Icon }, index) => <div key={shape} className={'stack-plate ' + shape}
          data-lit={focus === index} data-above={focus !== undefined && index > focus}>
          <div className="plate-grid" /><span className="plate-index">0{index + 1}</span>
          <Icon className="plate-glyph" size={51} strokeWidth={1.15} />
          <span className="plate-corner" /><span className="plate-scan" />
        </div>)}
      </div>
    </div>
    <div className="stack-scale"><span /><span /><span /><span /></div>
  </div>
}

export function WorkflowPreview({ active, onStage }: { active: number; onStage: (index: number) => void }) {
  const stage = buildStages[active]
  const Icon = stage.icon
  return <section className="workflow-preview" aria-labelledby="workflow-title">
    <div className="workflow-heading"><Fingerprint size={17} /><h2 id="workflow-title">The build pipeline</h2></div>
    <div className="workflow-steps" role="group" aria-label="Explore the four build stages">
      {buildStages.map(({ title }, index) => <button key={title} type="button" onClick={() => onStage(index)}
        aria-pressed={active === index} aria-controls="stage-explanation" className={'workflow-step' + (active === index ? ' is-current' : '')}>
        <span className="step-number">0{index + 1}</span><span>{title}</span>
      </button>)}
    </div>
    <div id="stage-explanation" className="workflow-explanation" aria-live="polite">
      <div key={stage.shape} className="workflow-explanation-inner"><Icon size={18} /><p>{stage.summary}</p></div>
    </div>
  </section>
}

export function StageTrack({ active, complete, paused }: { active: number; complete: boolean; paused: boolean }) {
  return <ol className="flight-track" aria-label="Build stages">
    {buildStages.map(({ title, icon: Icon }, index) => {
      const done = complete || index < active
      const current = !complete && index === active
      return <li key={title} className={'flight-stop' + (done ? ' is-done' : current ? ' is-current' : '') + (current && !paused ? ' moving' : '')}
        aria-current={current ? 'step' : undefined}>
        <div className="flight-stop-top">
          <span className="flight-node">{done ? <Check size={18} /> : <Icon size={18} />}</span>
          {index < buildStages.length - 1 && <span className="flight-connector" aria-hidden="true"><ArrowRight size={11} /></span>}
        </div>
        <span className="flight-step-label"><span>0{index + 1}</span>{title}</span>
        <span className="flight-status">{done ? 'Complete' : current ? (paused ? 'Needs review' : 'In progress') : 'Pending'}</span>
      </li>
    })}
  </ol>
}
