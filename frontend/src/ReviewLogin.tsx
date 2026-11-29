import { useEffect, useState } from 'react'
import { ArrowRight, Eye, EyeOff, KeyRound, LoaderCircle } from 'lucide-react'
import { EvidenceStack } from './Workflow'

export function ReviewLogin({ invalid }: { invalid: boolean }) {
  const [visible, setVisible] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  useEffect(() => {
    const restore = () => setSubmitting(false)
    window.addEventListener('pageshow', restore)
    return () => window.removeEventListener('pageshow', restore)
  }, [])
  return <main className="review-screen">
    <section className="review-story" aria-label="About ForgeAI">
      <div className="review-brand"><img src="/forge-mark.svg" alt="" width="44" height="44" /><span>Forge<span>AI</span></span></div>
      <EvidenceStack />
      <div className="review-story-copy">
        <h2>Build with <em>evidence.</em></h2>
        <p>ForgeAI turns a brief and source documents into an agent you can test, inspect, and hand off.</p>
      </div>
      <div className="review-index" aria-hidden="true"><span>01 Intake</span><span>02 Compile</span><span>03 Evaluate</span><span>04 Holdout</span></div>
    </section>
    <section className="review-access" aria-labelledby="review-title">
      <div className="review-card">
        <div className="review-key"><KeyRound size={22} strokeWidth={1.65} /></div>
        <p className="review-kicker">Reviewer access</p>
        <h1 id="review-title">Sign in to ForgeAI</h1>
        <p className="review-description">Use the reviewer credentials provided with your invitation.</p>
        {invalid && <p className="review-error" role="alert" id="review-error">The username or password was incorrect. Try again.</p>}
        <form method="post" action="/review-login" onSubmit={() => setSubmitting(true)}>
          <label htmlFor="review-user">Username</label>
          <input id="review-user" name="username" defaultValue="reviewer" autoComplete="username" required maxLength={100} />
          <label htmlFor="review-password">Password</label>
          <div className="review-password-field">
            <input id="review-password" name="password" type={visible ? 'text' : 'password'} autoComplete="current-password"
              required maxLength={500} aria-describedby={invalid ? 'review-error' : undefined} aria-invalid={invalid || undefined} />
            <button type="button" className="review-eye" onClick={() => setVisible(value => !value)} aria-label={visible ? 'Hide password' : 'Show password'}>
              {visible ? <EyeOff size={19} /> : <Eye size={19} />}
            </button>
          </div>
          <button className="review-submit" disabled={submitting} type="submit">{submitting ? 'Signing in…' : 'Sign in'}{submitting ? <LoaderCircle className="spin" size={19} /> : <ArrowRight size={20} />}</button>
        </form>
      </div>
    </section>
  </main>
}
