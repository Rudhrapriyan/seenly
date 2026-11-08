// public/login.html
import { Link, useSearchParams } from 'react-router-dom'
import { Form } from '../../api.jsx'
import { Head, Password } from '../../components.jsx'

export const path = '/login'
export const layout = 'header' // like the Java page: no site footer

export default function Login() {
  const [q] = useSearchParams()
  return (
    <main id="main" className="wrap page" style={{ maxWidth: 440 }}>
      <Head title="Log in | Sync" desc="Log in to your Sync account." />
      <h1>Log in</h1>
      {q.has('error') && <p className="flash error" role="alert">Wrong email or password, or your account isn't set up yet.</p>}
      {q.has('disabled') && <p className="flash error" role="alert">This account is turned off. Contact us if that's a mistake.</p>}
      {q.has('set') && <p className="flash ok" role="status">Password set. You can log in now.</p>}
      {q.has('logout') && <p className="flash ok" role="status">You're logged out.</p>}
      {q.has('verified') && <p className="flash ok" role="status">Email confirmed. You can log in now.</p>}
      {q.has('unverified') && <p className="flash wait" role="status">Please confirm your email first. We've sent you a new link; check your inbox and spam folder.</p>}
      {q.has('badlink') && <p className="flash error" role="alert">That link has expired or was already used. Log in and we'll send a new one.</p>}
      <Form className="card" action="/login">
        <label htmlFor="email">Email</label><input id="email" name="email" type="email" required autoComplete="username" />
        <label htmlFor="password">Password</label><Password id="password" name="password" required autoComplete="current-password" />
        <label className="check"><input type="checkbox" name="remember" value="true" defaultChecked />Keep me logged in on this device</label>
        <p className="small" style={{ margin: '6px 0 0' }}><Link to="/forgot-password">Forgot password?</Link></p>
        <p><button type="submit" className="hl">Log in</button></p>
      </Form>
      <p className="muted small">New here? <Link to="/signup">Sign up</Link></p>
    </main>
  )
}
