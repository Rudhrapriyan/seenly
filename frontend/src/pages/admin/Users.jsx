// admin/users.html
import { Link } from 'react-router-dom'
import { Form } from '../../api.jsx'
import { Flash, Head, Status } from '../../components.jsx'

export const path = '/admin/users'

export default function Users({ data }) {
  return (
    <main id="main" className="wrap">
      <Head title="Users | Sync" desc="Users" />
      <h1>Team</h1>
      <p className="crumb"><Link to="/admin/audit">Activity log</Link></p>
      <Flash />
      <div className="table"><table>
        <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Login</th><th>Status</th></tr></thead>
        <tbody>{data.rows.map(u => (
          <tr key={u.id}>
            <td>{u.role === 'staff' ? <Link to={`/admin/users/${u.id}`}>{u.name}</Link> : <span>{u.name}</span>}</td>
            <td>{u.email}</td><td>{u.role}</td><td>{u.has_login ? 'set up' : 'invite pending'}</td>
            <td><Status s={u.active ? 'active' : 'cancelled'} /></td></tr>
        ))}</tbody>
      </table></div>
      <Form action="/admin/users" className="panel" style={{ marginTop: 16 }}>
        <h2 style={{ marginTop: 0 }}>Add staff</h2>
        <p className="muted small">They start with no access. Set their sections on the next page. They get an email to set a password.</p>
        <div className="actions">
          <div><label htmlFor="name">Name</label><input id="name" name="name" required /></div>
          <div><label htmlFor="email">Email</label><input id="email" name="email" type="email" required /></div>
          <div><label htmlFor="phone">Phone</label><input id="phone" name="phone" /></div>
          <button>Add</button>
        </div>
      </Form>
    </main>
  )
}
