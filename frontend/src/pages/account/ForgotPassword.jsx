// public/forgot-password.html
import { Link, useSearchParams } from 'react-router-dom'
import { Form } from '../../api.jsx'
import { Head } from '../../components.jsx'

export const path = '/forgot-password'
export const layout = 'header' // like the Java page: no site footer

export default function ForgotPassword() {
  const [q] = useSearchParams()
  return (
    <main id="main" className="wrap page" style={{ maxWidth: 440 }}>
      <Head title="Forgot password | Sync" desc="Reset your Sync password." />
      <h1>Forgot password</h1>
      {q.has('sent') && <p className="flash ok" role="status">If that email has a Sync account, we've sent a link to set a new password. It works for 1 hour. Check your spam folder too.</p>}
      {!q.has('sent') && <Form className="card" action="/forgot-password">
        <p className="muted small" style={{ marginTop: 0 }}>Enter your account email. We'll send you a link to set a new password.</p>
        <label htmlFor="email">Email</label><input id="email" name="email" type="email" required maxLength={150} autoComplete="email" />
        <p><button type="submit" className="hl">Send link</button></p>
      </Form>}
      <p className="muted small"><Link to="/login">Back to log in</Link></p>
    </main>
  )
}
