// admin/audit.html
import { Link } from 'react-router-dom'
import { fmt } from '../../api.jsx'
import { Head } from '../../components.jsx'

export const path = '/admin/audit'

export default function Audit({ data }) {
  return (
    <main id="main" className="wrap">
      <Head title="Activity | Sync" desc="Activity log" />
      <h1>Activity</h1>
      <p className="muted">Everything anyone did: logins, approvals, edits, payments, messages. Passwords and keys are never recorded. Latest 500.</p>
      <div className="table"><table>
        <thead><tr><th>When</th><th>Who</th><th>Did</th><th>About</th><th>Details</th><th>IP</th></tr></thead>
        <tbody>
          {!data.rows.length && <tr><td className="empty" colSpan={6}>Nothing yet.</td></tr>}
          {data.rows.map(a => (
            <tr key={a.entity + a.id + a.action}>
              <td style={{ whiteSpace: 'nowrap' }}>{fmt(a.created_at, 'd MMM, h:mm a')}</td>
              <td>{a.user_id ? <Link to={`/admin/audit?user=${a.user_id}`}>{a.name}</Link> : <span>System</span>}</td>
              <td>{a.label}</td>
              <td>{a.student_id ? <Link to={`/admin/students/${a.student_id}#timeline`}>{a.student}</Link> : null}{' '}
                <span className="muted small">{a.entity + (a.entity_id != null ? ' #' + a.entity_id : '')}</span></td>
              <td className="small" style={{ maxWidth: 420, wordBreak: 'break-word' }}>{a.detail}</td>
              <td className="small muted">{a.ip}</td>
            </tr>
          ))}
        </tbody>
      </table></div>
    </main>
  )
}
