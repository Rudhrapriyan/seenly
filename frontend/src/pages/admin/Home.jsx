// admin/home.html
import { Link } from 'react-router-dom'
import { fmt } from '../../api.jsx'
import { Flash, Head, Status } from '../../components.jsx'

export const path = '/admin'

const Stat = ({ n, to, k }) => n != null && (
  <Link className={'stat ' + (n === 0 ? 'calm' : 'due')} to={to}><span className="k">{k}</span><span className="v">{n}</span></Link>
)

export default function Home({ data: d }) {
  return (
    <main id="main" className="wrap">
      <Head title="Admin | Sync" desc="Admin" />
      <h1>Today</h1>
      <p className="muted">{fmt(d.today, 'EEEE d MMMM')}</p>
      <Flash />
      <div className="stats">
        <Stat n={d.newEnquiries} to="/admin/enquiries?status=new" k="New enquiries" />
        <Stat n={d.feedback} to="/admin/posts?status=changes_requested" k="Feedback to handle" />
        <Stat n={d.failed} to="/admin/posts?status=failed" k="Failed posts" />
        <Stat n={d.unreadChats} to="/admin/messages" k="Chats waiting for a reply" />
        <Stat n={d.reviewsDue} to="/admin/reviews" k="Reviews to approve" />
        <Stat n={d.rewardsDue} to="/admin/referrals" k="Referral rewards due" />
      </div>

      {d.held?.length > 0 && <>
        <h2>On hold: the student left a message</h2>
        <div className="table"><table>
          <thead><tr><th>Post</th><th>Student</th></tr></thead>
          <tbody>{d.held.map(h => <tr key={h.id}><td><Link to={`/admin/posts/${h.id}#comments`}>{h.title}</Link></td><td>{h.student_name}</td></tr>)}</tbody>
        </table></div>
      </>}

      {d.atRisk?.length > 0 && <>
        <h2>LinkedIn not ready, posts due in 7 days</h2>
        <div className="table"><table>
          <thead><tr><th>Student</th><th>LinkedIn</th><th>Upcoming posts</th></tr></thead>
          <tbody>{d.atRisk.map(r => <tr key={r.student_id}>
            <td><Link to={`/admin/students/${r.student_id}#publishing`}>{r.name}</Link></td>
            <td><Status s={r.linkedin_status} /></td>
            <td>{r.upcoming}</td></tr>)}</tbody>
        </table></div>
      </>}

      {d.followUps?.length > 0 && <>
        <h2>Follow-ups due</h2>
        <div className="table"><table>
          <thead><tr><th>Name</th><th>Phone</th><th>Due</th></tr></thead>
          <tbody>{d.followUps.map(e => <tr key={e.id}>
            <td><Link to={`/admin/enquiries/${e.id}`}>{e.name}</Link></td><td>{e.phone}</td>
            <td className="nowrap">{fmt(e.follow_up_on)}</td></tr>)}</tbody>
        </table></div>
      </>}

      {d.expiring?.length > 0 && <>
        <h2>Plans ending this week (collect payment)</h2>
        <div className="table"><table>
          <thead><tr><th>Student</th><th>Phone</th><th>Ends</th></tr></thead>
          <tbody>{d.expiring.map((e, i) => <tr key={i}>
            <td><Link to={`/admin/students/${e.student_id}`}>{e.name}</Link></td><td>{e.phone}</td>
            <td className="nowrap">{fmt(e.ends_on)}</td></tr>)}</tbody>
        </table></div>
      </>}
    </main>
  )
}
