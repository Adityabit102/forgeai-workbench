import { useEffect, useState, type FormEvent } from 'react'
import { Sign } from './Marks'
import { ReviewOpening } from './ReviewOpening'

export function ReviewLogin({ invalid }: { invalid: boolean }) {
  const [visible, setVisible] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [credentialsError, setCredentialsError] = useState(invalid)
  const [connectionError, setConnectionError] = useState(false)
  useEffect(() => {
    const restore = () => setSubmitting(false)
    window.addEventListener('pageshow', restore)
    return () => window.removeEventListener('pageshow', restore)
  }, [])

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting) return
    const form = event.currentTarget
    const data = new FormData(form)
    setSubmitting(true)
    setCredentialsError(false)
    setConnectionError(false)
    try {
      const response = await fetch(form.action, {
        method: 'POST', headers: { Accept: 'application/json' }, body: data,
        signal: AbortSignal.timeout(15000),
      })
      if (response.status === 401) {
        setCredentialsError(true)
      } else if (response.ok) {
        const result: { next: string } = await response.json()
        window.location.replace(result.next)
        return
      } else {
        setConnectionError(true)
      }
    } catch {
      setConnectionError(true)
    }
    setSubmitting(false)
  }

  return <><main className="review-screen" inert={submitting}>
    <header className="review-mast">
      <div className="review-brand"><img src="/forge-mark.svg" alt="" width="40" height="40" /><span>ForgeAI</span></div>
      <span>Agent workbench</span>
    </header>
    <section className="review-story" aria-label="See a sample ForgeAI citation">
      <h2>Trace the answer<br />back to the page.</h2>
      <figure className="review-exhibit">
        <div className="exhibit-label"><span>EXAMPLE SOURCE</span><span>PAGE 1 · §3</span></div>
        <blockquote>The standard hybrid schedule allows <mark>up to two remote workdays each week</mark> for eligible shore staff.</blockquote>
        <figcaption><span>hybrid-work.pdf</span><span>Fictional policy excerpt</span></figcaption>
      </figure>
    </section>
    <section className="review-access" aria-labelledby="review-title">
      <div className="review-card">
        <p className="review-kicker">Reviewer access</p>
        <h1 id="review-title">Sign in to ForgeAI</h1>
        <p className="review-description">Enter the credentials shared with your review invitation.</p>
        {(credentialsError || connectionError) && <p className="review-error" role="alert" id="review-error">
          {credentialsError ? 'The username or password was incorrect. Try again.' : 'Sign-in could not complete. Try again.'}
        </p>}
        <form method="post" action="/review-login" onSubmit={signIn}>
          <label htmlFor="review-user">Username</label>
          <input id="review-user" name="username" defaultValue="reviewer" autoComplete="username" required maxLength={100} />
          <label htmlFor="review-password">Password</label>
          <div className="review-password-field">
            <input id="review-password" name="password" type={visible ? 'text' : 'password'} autoComplete="current-password"
              required maxLength={500} aria-describedby={credentialsError ? 'review-error' : undefined} aria-invalid={credentialsError || undefined} />
            <button type="button" className="review-eye" onClick={() => setVisible(value => !value)} aria-label={visible ? 'Hide password' : 'Show password'}>
              {visible ? 'Hide' : 'Show'}
            </button>
          </div>
          <button className="review-submit" disabled={submitting} type="submit">{submitting ? 'Signing in…' : 'Sign in'}<Sign name={submitting ? 'wait' : 'next'} /></button>
        </form>
      </div>
    </section>
  </main>{submitting && <ReviewOpening phase="sign-in" />}</>
}
