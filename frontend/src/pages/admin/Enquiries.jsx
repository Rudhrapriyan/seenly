// admin/enquiries.html
import { Link } from 'react-router-dom'
import { cap, fmt } from '../../api.jsx'
import { Head, Status } from '../../components.jsx'

export const path = '/admin/enquiries'

export const who = e => (e.segment === 'professional' ? (e.job_title || 'Professional') + (e.company != null ? ', ' + e.company : '') : e.college)
export const wa = phone => 'https://wa.me/91' + String(phone || '').slice(-10)

export default function Enquiries({ data: { rows, status } }) {
  return (
    <main id="main" className="wrap">
      <Head title="Enquiries | Sync" desc="Enquiries" />
      <h1>Enquiries</h1>
      <nav className="tabs" aria-label="Filter">
        <Link to="/admin/enquiries" aria-current={status == null ? 'page' : undefined}>All</Link>
        {['new', 'contacted', 'converted', 'lost'].map(s =>
          <Link key={s} to={`/admin/enquiries?status=${s}`} aria-current={status === s ? 'page' : undefined}>{cap(s)}</Link>)}
      </nav>
      <div className="table"><table>
        <thead><tr><th>When</th><th>Name</th><th>Phone</th><th>Who</th><th>LinkedIn</th><th>Plan</th><th>Status</th><th>Follow up</th></tr></thead>
        <tbody>
          {!rows.length && <tr><td className="empty" colSpan={8}>No enquiries.</td></tr>}
          {rows.map(e => <tr key={e.id}>
            <td>{fmt(e.created_at, 'd MMM')}</td>
            <td><Link to={`/admin/enquiries/${e.id}`}>{e.name}</Link></td>
            <td><a href={wa(e.phone)}>{e.phone}</a></td>
            <td>{who(e)}</td><td>{e.linkedin_status === 'new' ? 'From scratch' : 'Has account'}</td><td>{e.plan}</td>
            <td><Status s={e.status} /></td>
            <td className="nowrap">{fmt(e.follow_up_on)}</td>
          </tr>)}
        </tbody>
      </table></div>
    </main>
  )
}
