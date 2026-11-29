import { Sign } from './Marks'
import { EvidenceDepth } from './WorkbenchDepth'

const buildStages = [
  { title: 'Intake', summary: 'Read the brief against the source material. Flag requests that the documents cannot support.', label: 'SOURCE', headline: 'Hybrid work policy', note: 'Page 1 · §3', lines: ['Eligible shore staff', 'Up to two remote workdays a week'], result: 'Supported by the source' },
  { title: 'Compile', summary: 'Turn the approved scope into an agent definition with retrieval rules and allowed tools.', label: 'DEFINITION', headline: 'Shore people assistant', note: 'Scope · hybrid work', lines: ['Retrieve the applicable section', 'Cite the page with each answer'], result: 'Rule recorded in the definition' },
  { title: 'Evaluate & repair', summary: 'Score document-backed cases and retain a repair only when the evidence justifies it.', label: 'EVALUATION', headline: 'How many remote days?', note: 'Case E01 · answerable', lines: ['Expected answer: up to two', 'Expected citation: page 1, §3'], result: 'Answer and citation checked' },
  { title: 'Holdout', summary: 'Run unseen questions against the retained agent and record the remaining gaps.', label: 'HOLDOUT', headline: 'Is remote work capped?', note: 'Held-out wording', lines: ['Ask the same policy a different way', 'Compare with the source passage'], result: 'Checked after the definition was retained' },
] as const

export function EvidenceSheet({ active }: { active: number }) {
  const stage = buildStages[active]
  return <div className="evidence-illustration" aria-hidden="true">
    <EvidenceDepth active={active} />
    <div className="register-marks"><i /><i /><i /><i /></div>
    <div className="sheet-perspective">
      <div className="sheet-backing" />
      <div className="sheet-set" key={stage.label}>
        <div className="sheet-ledger"><span>SHORE PEOPLE POLICY</span><span>0{active + 1} / 04</span></div>
        <div className="sheet-inner">
          <span className="sheet-label">{stage.label}</span>
          <strong>{stage.headline}</strong>
          <span className="sheet-note">{stage.note}</span>
          <div className="sheet-lines">{stage.lines.map(line => <p key={line}>{line}</p>)}</div>
          <span className="sheet-result">{stage.result}</span>
        </div>
      </div>
    </div>
  </div>
}

export function WorkflowPreview({ active, onStage }: { active: number; onStage: (index: number) => void }) {
  const stage = buildStages[active]
  return <section className="workflow-preview" aria-labelledby="workflow-title">
    <h2 id="workflow-title">From brief to holdout</h2>
    <div className="workflow-steps" role="group" aria-label="Explore the four build stages">
      {buildStages.map(({ title }, index) => <button key={title} type="button" onClick={() => onStage(index)}
        aria-pressed={active === index} aria-controls="stage-explanation" className="workflow-step">
        <span className="step-number">0{index + 1}</span><span>{title}</span>
      </button>)}
    </div>
    <div id="stage-explanation" className="workflow-explanation" aria-live="polite">
      <p key={stage.label}>{stage.summary}</p>
    </div>
  </section>
}

export function StageTrack({ active, complete, paused }: { active: number; complete: boolean; paused: boolean }) {
  return <ol className="flight-track" aria-label="Build stages">
    {buildStages.map(({ title }, index) => {
      const done = complete || index < active
      const current = !complete && index === active
      return <li key={title} className={'flight-stop' + (done ? ' is-done' : current ? ' is-current' : '') + (current && !paused ? ' moving' : '')}
        aria-current={current ? 'step' : undefined}>
        <span className="flight-index">0{index + 1}</span>
        <span className="flight-step-label">{title}</span>
        <span className="flight-status">{done && <Sign name="complete" />}{done ? 'Complete' : current ? (paused ? 'Needs review' : 'In progress') : 'Pending'}</span>
      </li>
    })}
  </ol>
}
