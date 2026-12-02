// admin/reviews.html
import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { Form, cap, fmt } from '../../api.jsx'
import { Flash, Head } from '../../components.jsx'

export const path = '/admin/reviews'

export default function Reviews({ data }) {
  const { rows } = data
  const ver = useMemo(() => JSON.stringify(data), [data])
  return (
    <main id="main" className="wrap" style={{ maxWidth: 860 }}>
      <Head title="Reviews | Sync" desc="Reviews" />
      <h1>Reviews</h1>
      <p className="muted">What clients wrote about Sync. Approved ones show on the home page, newest 6 first. Fix typos or trim before approving; the client's own words stay theirs.</p>
      <Flash />
      {!rows.length && <p className="panel muted">No reviews yet. Clients can write one from their home page.</p>}
      {rows.map(r => <Form key={r.id + ver} action={`/admin/reviews/${r.id}`} className="panel">
        <p style={{ marginTop: 0 }}><Link to={`/admin/students/${r.student_id}`}>{r.name}</Link>{' '}
          <span className={'st st-' + (r.status === 'approved' ? 'published' : r.status === 'pending' ? 'pending_approval' : 'draft')}>{cap(r.status)}</span>{' '}
          <span className="small muted">{fmt(r.created_at)}</span></p>
        <label htmlFor={'body' + r.id}>Review</label>
        <textarea id={'body' + r.id} name="body" required maxLength={1000} defaultValue={r.body} />
        <div className="grid2">
          <div><label htmlFor={'as' + r.id}>Shown as</label><input id={'as' + r.id} name="shownAs" required maxLength={120} defaultValue={r.shown_as} /></div>
          <div><label htmlFor={'rating' + r.id}>Stars</label>
            <select id={'rating' + r.id} name="rating" defaultValue={r.rating}>{[5, 4, 3, 2, 1].map(n => <option key={n} value={n}>{n}</option>)}</select></div>
        </div>
        <div className="actions">
          <button name="status" value="approved">{r.status === 'approved' ? 'Save' : 'Approve and publish'}</button>
          <button className="ghost" name="status" value="hidden">{r.status === 'hidden' ? 'Save, keep hidden' : 'Hide'}</button>
        </div>
      </Form>)}
    </main>
  )
}
