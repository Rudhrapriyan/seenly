// admin/user.html
import { Link } from 'react-router-dom'
import { Form, cap } from '../../api.jsx'
import { Flash, Head } from '../../components.jsx'

export const path = '/admin/users/:id'

export default function User({ data }) {
  const { u, levels } = data
  return (
    <main id="main" className="wrap" style={{ maxWidth: 700 }}>
      <Head title="Staff | Sync" desc="Staff" />
      <p className="crumb"><Link to="/admin/users">Team</Link></p>
      <h1>{u.name}</h1>
      <p className="muted">{u.email}</p>
      <Flash />
      <Form action={`/admin/users/${u.id}/perms`} className="panel" key={u.id}>
        <h2 style={{ marginTop: 0 }}>Access</h2>
        <div className="table"><table>
          <thead><tr><th>Section</th><th>None</th><th>View</th><th>Edit</th></tr></thead>
          <tbody>{levels.map(l => (
            <tr key={l.module}>
              <th scope="row">{cap(l.module)}</th>
              {['none', 'view', 'edit'].map(lv => <td key={lv}>
                <input type="radio" name={'perm_' + l.module} value={lv} defaultChecked={l.level === lv} aria-label={l.module + ' ' + lv} /></td>)}
            </tr>
          ))}</tbody>
        </table></div>
        <p><button>Save access</button></p>
      </Form>
      <div className="actions" style={{ marginTop: 12 }}>
        <Form action={`/admin/users/${u.id}/invite`}><button className="ghost sm">Resend invite</button></Form>
        <Form action={`/admin/users/${u.id}/active`}><button className={'sm' + (u.active ? ' danger' : '')}>{u.active ? 'Deactivate' : 'Reactivate'}</button></Form>
      </div>
    </main>
  )
}
