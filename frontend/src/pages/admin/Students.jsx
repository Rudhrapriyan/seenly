// admin/students.html
import { Link, useNavigate } from 'react-router-dom'
import { Form, fmt, useSession } from '../../api.jsx'
import { Flash, Head, Status } from '../../components.jsx'
import { who } from './Enquiries.jsx'

export const path = '/admin/students'

export default function Students({ data: { rows, allPlans, f } }) {
  const { can } = useSession()
  const nav = useNavigate()
  const filter = e => { // method="get": the filled fields become the query string
    e.preventDefault()
    nav('/admin/students?' + new URLSearchParams(new FormData(e.currentTarget)))
  }
  return (
    <main id="main" className="wrap">
      <Head title="Clients | Sync" desc="Clients" />
      <h1>Clients</h1>
      <Flash />
      <form method="get" className="filters" onSubmit={filter} key={JSON.stringify(f)}>
        <div><label htmlFor="segment">Type</label><select id="segment" name="segment" defaultValue={f.segment}><option value="">Everyone</option>
          <option value="student">Students</option><option value="professional">Professionals</option></select></div>
        <div><label htmlFor="plan">Plan</label><select id="plan" name="plan" defaultValue={f.plan}><option value="">Any</option>
          {allPlans.map(p => <option key={p.id} value={String(p.id)}>{p.name}</option>)}</select></div>
        <div><label htmlFor="college">College or company</label><input id="college" name="college" defaultValue={f.college} /></div>
        <div><label htmlFor="status">Status</label><select id="status" name="status" defaultValue={f.status}><option value="">Any</option>
          {['active', 'lapsed', 'none', 'cancelled'].map(s => <option key={s} value={s}>{s}</option>)}</select></div>
        <div><label htmlFor="referredBy">Referred by (code)</label><input id="referredBy" name="referredBy" defaultValue={f.referredBy} /></div>
        <button className="ghost">Filter</button>
      </form>
      <div className="table" style={{ marginTop: 16 }}><table>
        <thead><tr><th>Name</th><th>Phone</th><th>Who</th><th>Plan</th><th>Ends</th><th>Status</th><th>Code</th><th>Referred by</th></tr></thead>
        <tbody>
          {!rows.length && <tr><td className="empty" colSpan={8}>Nobody matches these filters.</td></tr>}
          {rows.map(s => <tr key={s.id}>
            <td><Link to={`/admin/students/${s.id}`}>{s.name}</Link></td>
            <td>{s.phone}</td>
            <td><span>{who(s)}</span> {s.linkedin_status === 'new' && <span className="st st-pending_approval">New to LinkedIn</span>}</td>
            <td>{s.plan}</td><td className="nowrap">{fmt(s.ends_on)}</td>
            <td><Status s={s.status} /></td>
            <td>{s.ref_code}</td><td>{s.referred_code}</td>
          </tr>)}
        </tbody>
      </table></div>

      {can.students === 'edit' && <details style={{ marginTop: 24 }}>
        <summary>Add a client directly</summary>
        <Form action="/admin/students">
          <div className="grid2">
            <div><label htmlFor="n-name">Name</label><input id="n-name" name="name" required /></div>
            <div><label htmlFor="n-email">Email</label><input id="n-email" name="email" type="email" required /></div>
            <div><label htmlFor="n-phone">Phone</label><input id="n-phone" name="phone" required /></div>
            <div><label htmlFor="n-college">College</label><input id="n-college" name="college" /></div>
            <div><label htmlFor="n-year">Year</label><input id="n-year" name="year" /></div>
            <div><label htmlFor="n-branch">Branch</label><input id="n-branch" name="branch" /></div>
            <div><label htmlFor="n-ref">Referral code</label><input id="n-ref" name="referralCode" /></div>
            <div><label htmlFor="n-seg">Type</label><select id="n-seg" name="segment"><option value="student">Student</option><option value="professional">Working professional</option></select></div>
            <div><label htmlFor="n-title">Role (professionals)</label><input id="n-title" name="jobTitle" /></div>
            <div><label htmlFor="n-co">Company (professionals)</label><input id="n-co" name="company" /></div>
            <div><label htmlFor="n-li">LinkedIn</label><select id="n-li" name="linkedinStatus"><option value="has_account">Has an account</option><option value="new">Starting from scratch</option></select></div>
          </div>
          <p><button>Add client</button></p>
        </Form>
      </details>}
    </main>
  )
}
