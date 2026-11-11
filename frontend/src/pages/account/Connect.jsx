// public/connect.html
import { Link } from 'react-router-dom'
import { Head } from '../../components.jsx'

export const path = '/connect/:token'
export const layout = 'header' // like the Java page: no site footer

export default function Connect({ data }) {
  return (
    <main id="main" className="wrap">
      <Head title="Sync your LinkedIn | Sync" desc="Sync your LinkedIn profile and get more reach." />
      <div className="card connect-card">
        {data.valid && !data.connected && <>
          <h1 style={{ fontSize: '2rem' }}>{'Hi ' + data.firstName + ', sync your LinkedIn'}</h1>
          <p>This lets Sync post the updates you approve. It takes a minute.</p>
          <ol className="connect-steps">
            <li>Tap <strong>Continue to LinkedIn</strong>.</li>
            <li>Log in to LinkedIn on LinkedIn's own page if it asks.</li>
            <li>Tap <strong>Allow</strong>. LinkedIn may show the name of our posting partner; that's us.</li>
          </ol>
          {/* server-side redirect to the provider, so a plain link */}
          <p><a className="btn hl" href={`/connect/${data.token}/go`}>Continue to LinkedIn</a></p>
          <p className="hint">You can remove access any time in LinkedIn: Settings, Data privacy, Permitted services.</p>
        </>}
        {data.valid && data.connected && <>
          <h1 style={{ fontSize: '2rem' }}>You're synced</h1>
          <p>Your LinkedIn is linked to Sync. Nothing else to do here; we'll email you when your first post is ready to check.</p>
          <p><Link className="btn" to="/login">Go to my account</Link></p>
        </>}
        {!data.valid && <>
          <h1 style={{ fontSize: '2rem' }}>This link has expired</h1>
          <p>Sync links work for 7 days. Message us on WhatsApp and we'll send you a fresh one.</p>
        </>}
      </div>
    </main>
  )
}
