export function ReviewOpening({ phase }: { phase: 'sign-in' | 'workbench' }) {
  const signingIn = phase === 'sign-in'
  return <section className="review-opening" role="status" aria-live="polite">
    <div className="opening-register">
      <header className="opening-mast">
        <img src="/forge-mark.svg" alt="" width="38" height="38" />
        <span>ForgeAI</span>
      </header>
      <div className="opening-index" aria-hidden="true">
        <span className="opening-sheet opening-sheet-back" />
        <span className="opening-sheet opening-sheet-middle" />
        <div className="opening-sheet opening-sheet-front">
          <span className="opening-folio">WORKSPACE REGISTER</span>
          <div className="opening-rules"><i /><i /><i /></div>
          <span className="opening-highlight" />
        </div>
      </div>
      <h1>{signingIn ? 'Checking reviewer access' : 'Opening the workbench'}</h1>
      <p>{signingIn ? 'Verifying your sign-in.' : 'Loading sample briefs and run history.'}</p>
    </div>
  </section>
}
