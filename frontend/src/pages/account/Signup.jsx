// public/signup.html
import { Link, Navigate, useSearchParams } from 'react-router-dom'
import { Form, usePage } from '../../api.jsx'
import { Head, Password } from '../../components.jsx'

export const path = '/signup'
export const layout = 'header' // like the Java page: no site footer

export default function Signup({ data }) {
  const [q] = useSearchParams()
  const { flash } = usePage()
  if (data.redirect) return <Navigate to={data.redirect} replace />
  const form = data.form
  return (
    <main id="main" className="wrap page" style={{ maxWidth: 520 }}>
      <Head title="Sign up | Sync" desc="Create your Sync account." />
      <h1>Sign up</h1>
      {q.has('sent') ? (
        <div className="flash ok" role="status">
          <strong>Check your email.</strong> We've sent you a link to confirm your address. It works for 24 hours; look in spam if you don't see it.
          Once confirmed, <Link to="/login">log in</Link>.
        </div>
      ) : (<>
        <p className="lead">Make your account, then tell us what you need. We'll call or WhatsApp you within a day.</p>
        <Form className="card" action="/signup">
          {flash?.error && <p className="flash error" role="alert">{flash.error}</p>}
          <label htmlFor="name">Name</label><input id="name" name="name" defaultValue={form.name} required maxLength={100} autoComplete="name" />
          <label htmlFor="email">Email</label><input id="email" name="email" type="email" defaultValue={form.email} required maxLength={150} autoComplete="email" />
          <label htmlFor="phone">WhatsApp number</label><input id="phone" name="phone" defaultValue={form.phone} required inputMode="tel" autoComplete="tel" maxLength={20} />
          <fieldset className="choice">
            <legend>I am</legend>
            <label className="check"><input type="radio" name="segment" value="student" defaultChecked={form.segment !== 'professional'} />A college student</label>
            <label className="check"><input type="radio" name="segment" value="professional" defaultChecked={form.segment === 'professional'} />A working professional</label>
          </fieldset>
          <fieldset className="choice">
            <legend>LinkedIn</legend>
            <label className="check"><input type="radio" name="linkedinStatus" value="has_account" defaultChecked={form.linkedinStatus !== 'new'} />I have an account</label>
            <label className="check"><input type="radio" name="linkedinStatus" value="new" defaultChecked={form.linkedinStatus === 'new'} />I'm starting from scratch</label>
          </fieldset>
          <label htmlFor="password">Password</label><Password id="password" name="password" required minLength={8} maxLength={72} autoComplete="new-password" />
          <label htmlFor="confirm">Type it again</label><Password id="confirm" name="confirm" required minLength={8} maxLength={72} autoComplete="new-password" />
          <label htmlFor="message">What do you want help with? (optional)</label>
          <textarea id="message" name="message" maxLength={3000} style={{ minHeight: 80 }} defaultValue={form.message} />
          <label htmlFor="referralCode">Referral code (optional)</label><input id="referralCode" name="referralCode" defaultValue={form.referralCode} maxLength={30} />
          <div hidden><label htmlFor="website">Website</label><input id="website" name="website" tabIndex={-1} autoComplete="off" /></div>
          <p><button type="submit" className="hl">Create account</button></p>
        </Form>
        <p className="muted small">Already have an account? <Link to="/login">Log in</Link></p>
      </>)}
    </main>
  )
}
