// public/verify-email.html
import { Link } from 'react-router-dom'
import { Form, usePage } from '../../api.jsx'
import { Head, Password } from '../../components.jsx'

export const path = '/verify-email'
export const layout = 'header' // like the Java page: no site footer

export default function VerifyEmail({ data }) {
  const { flash } = usePage()
  return (
    <main id="main" className="wrap page" style={{ maxWidth: 440 }}>
      <Head title="Confirm your email | Sync" desc="Confirm your Sync email." />
      <h1>Confirm your email</h1>
      {!data.valid && <p className="flash error" role="alert">This link has expired or was already used. <Link to="/login">Log in</Link> and we'll send a new one.</p>}
      {data.valid && <Form className="card" action="/verify-email">
        <p>Enter the password you chose when you signed up.</p>
        {flash?.error && <p className="flash error" role="alert">{flash.error}</p>}
        <input type="hidden" name="token" defaultValue={data.token} />
        <label htmlFor="password">Password</label><Password id="password" name="password" required maxLength={72} autoComplete="current-password" />
        <p><button type="submit" className="hl">Confirm email</button></p>
        <p className="small"><Link to="/forgot-password">Forgot password</Link></p>
      </Form>}
    </main>
  )
}
