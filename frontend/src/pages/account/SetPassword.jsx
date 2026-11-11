// public/set-password.html
import { Link } from 'react-router-dom'
import { Form, usePage } from '../../api.jsx'
import { Head, Password } from '../../components.jsx'

export const path = '/set-password'
export const layout = 'header' // like the Java page: no site footer

export default function SetPassword({ data }) {
  const { flash } = usePage()
  return (
    <main id="main" className="wrap page" style={{ maxWidth: 440 }}>
      <Head title="Set your password | Sync" desc="Set your Sync password." />
      <h1>Set your password</h1>
      {!data.valid && <p className="flash error" role="alert">This link has expired or was already used. <Link to="/forgot-password">Get a new link</Link>.</p>}
      {data.valid && <Form className="card" action="/set-password">
        {flash?.error && <p className="flash error" role="alert">{flash.error}</p>}
        <input type="hidden" name="token" defaultValue={data.token} />
        <label htmlFor="password">New password</label><Password id="password" name="password" required minLength={8} maxLength={72} autoComplete="new-password" />
        <label htmlFor="confirm">Type it again</label><Password id="confirm" name="confirm" required minLength={8} maxLength={72} autoComplete="new-password" />
        <p><button type="submit" className="hl">Save password</button></p>
      </Form>}
    </main>
  )
}
