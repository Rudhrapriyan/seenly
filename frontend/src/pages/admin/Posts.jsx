// admin/posts.html
import { Link, useNavigate } from 'react-router-dom'
import { fmt, useSession } from '../../api.jsx'
import { Calendar, Flash, Head, Status } from '../../components.jsx'

export const path = '/admin/posts'

const STATUSES = ['draft', 'pending_approval', 'changes_requested', 'approved', 'scheduled', 'published', 'failed']

export default function Posts({ data }) {
  const { can } = useSession()
  const nav = useNavigate()
  const { f } = data
  const cur = s => (f.status === s ? 'page' : undefined)
  const filter = e => {
    e.preventDefault()
    nav('/admin/posts?' + new URLSearchParams(new FormData(e.currentTarget)).toString())
  }
  return (
    <main id="main" className="wrap">
      <Head title="Posts | Sync" desc="Posts" />
      <h1>Posts</h1>
      <Flash />
      <nav className="tabs" aria-label="Quick filters">
        <Link to="/admin/posts" aria-current={cur('')}>All</Link>
        <Link to="/admin/posts?status=changes_requested" aria-current={cur('changes_requested')}>Feedback inbox</Link>
        <Link to="/admin/posts?status=pending_approval" aria-current={cur('pending_approval')}>Waiting on student</Link>
        <Link to="/admin/posts?status=failed" aria-current={cur('failed')}>Failed</Link>
        {can?.posts === 'edit' && <Link className="btn sm" to="/admin/posts/new">New post</Link>}
      </nav>
      <form method="get" className="filters" key={f.student + '|' + f.status} onSubmit={filter}>
        <input type="hidden" name="m" value={data.month} />
        <div><label htmlFor="student">Student</label><select id="student" name="student" defaultValue={f.student}><option value="">All</option>
          {data.students.map(s => <option key={s.id} value={String(s.id)}>{s.name}</option>)}</select></div>
        <div><label htmlFor="status">Status</label><select id="status" name="status" defaultValue={f.status}><option value="">Any</option>
          {STATUSES.map(s => <option key={s} value={s}>{s}</option>)}</select></div>
        <button className="ghost">Filter</button>
      </form>

      <Calendar weeks={data.weeks} month={data.month} base={`/admin/posts?student=${f.student}&status=${f.status}`} link="/admin/posts/" showStudent pending={data.pending} />

      <h2>Recently updated</h2>
      <div className="table"><table>
        <thead><tr><th>Student</th><th>Title</th><th>Scheduled</th><th>Status</th><th>Updated</th></tr></thead>
        <tbody>
          {!data.list.length && <tr><td className="empty" colSpan={5}>No posts.</td></tr>}
          {data.list.map(p => (
            <tr key={p.id}>
              <td>{p.student_name}</td>
              <td><Link to={`/admin/posts/${p.id}`}>{p.title}</Link></td>
              <td>{p.scheduled_at ? fmt(p.scheduled_at, 'd MMM HH:mm') : ''}</td>
              <td><Status s={p.status} /></td>
              <td>{fmt(p.updated_at, 'd MMM HH:mm')}</td>
            </tr>
          ))}
        </tbody>
      </table></div>
    </main>
  )
}
