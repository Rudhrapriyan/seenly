// admin/post.html: the post editor (new and existing)
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Form, fmt, useSession } from '../../api.jsx'
import { Flash, Head, Status } from '../../components.jsx'

export const paths = ['/admin/posts/new', '/admin/posts/:id']

const resetOnOk = (res, f) => res.redirect && f.reset()

export default function Post({ data }) {
  const { can } = useSession()
  const edit = can?.posts === 'edit'
  const { post, editable } = data
  const [count, setCount] = useState((post.body || '').length)
  const approvedBy = post.approved_via === 'auto' ? ' automatically (no reply)' : post.approved_via === 'staff' ? ' by staff for the student' : ' by the student'
  return (
    <main id="main" className="wrap" style={{ maxWidth: 860 }}>
      <Head title="Post | Sync" desc="Post" />
      <p className="crumb"><Link to="/admin/posts">Posts</Link></p>
      <h1>{post.id != null ? post.title : 'New post'}</h1>
      <Flash />
      {post.id != null && <p><Status s={post.status} />
        <span>{' for ' + post.student_name}</span>
        {post.provider_post_id && <span className="muted small">{' · provider id ' + post.provider_post_id}</span>}</p>}
      {post.error != null && post.status === 'failed' && <p className="flash error">{'Failed: ' + post.error}</p>}
      {post.status === 'pending_approval' && <p className="flash wait">
        {post.auto_approve_at != null ? 'Auto-approves ' + fmt(post.auto_approve_at, 'EEE d MMM, h:mm a') + ' unless the student replies or leaves a message.'
          : 'Waiting for the student. Auto-approval is off or on hold for this post.'}</p>}
      {post.approved_at != null && <p className="muted">{'Approved ' + fmt(post.approved_at, 'd MMM, h:mm a') + approvedBy}</p>}
      {(post.status === 'pending_approval' || post.status === 'changes_requested') && edit &&
        <Form action={`/admin/posts/${post.id}/approve`} className="panel row" style={{ marginBottom: 16 }}>
          <div className="grow"><label htmlFor="how" style={{ marginTop: 0 }}>Student approved on a call or WhatsApp? Record it</label>
            <input id="how" name="how" required maxLength={200} placeholder="e.g. WhatsApp, 3 Nov 7pm" /></div>
          <button className="go sm">Approve for student</button>
        </Form>}

      {data.ideas != null && <details className="panel" style={{ marginBottom: 16 }} open={post.id == null || undefined}>
        <summary>{data.goal != null ? 'Goal: ' + data.goal : 'No goal set yet. Post ideas'}</summary>
        {data.goalNotes && <p className="small muted">{data.goalNotes}</p>}
        {data.conditions && <p className="small"><strong>Their conditions while posting:</strong> <span style={{ whiteSpace: 'pre-wrap' }}>{data.conditions}</span></p>}
        <ul>{data.ideas.map(i => <li key={i}>{i}</li>)}</ul>
      </details>}

      <Form action="/admin/posts" encType="multipart/form-data" className="panel">
        <fieldset disabled={!editable} style={{ border: 0, padding: 0, margin: 0 }}>
          <input type="hidden" name="id" value={post.id ?? ''} />
          <div className="grid2">
            <div><label htmlFor="studentId">Student</label><select id="studentId" name="studentId" required disabled={post.id != null} defaultValue={post.student_id ? String(post.student_id) : ''}>
              <option value="">Choose</option>
              {data.students.map(s => <option key={s.id} value={String(s.id)}>{s.name}</option>)}</select>
              {post.id != null && <input type="hidden" name="studentId" value={post.student_id} />}</div>
            <div><label htmlFor="scheduledAt">Scheduled for</label>
              <input id="scheduledAt" name="scheduledAt" type="datetime-local" required defaultValue={post.scheduled_at ? fmt(post.scheduled_at, "yyyy-MM-dd'T'HH:mm") : ''} /></div>
          </div>
          <label htmlFor="title">Title (internal, the student sees it too)</label><input id="title" name="title" defaultValue={post.title} required maxLength={150} />
          <label htmlFor="body">Post text</label>
          <textarea id="body" name="body" required maxLength={3000} style={{ minHeight: 280 }} defaultValue={post.body} onInput={e => setCount(e.target.value.length)} />
          <p className="muted small"><span id="count">{count}</span>/3000 characters</p>
          <label htmlFor="image">Image (PNG, JPEG or WebP, up to 5 MB)</label><input id="image" name="image" type="file" accept="image/png,image/jpeg,image/webp" />
          {post.image_path && <p><img src={post.image_path} alt="Current image" width="300" loading="lazy" /></p>}
          {editable && <p className="actions">
            <button name="action" value="save" className="ghost">Save</button>
            {post.status === 'draft' && <button name="action" value="send">Save and send to student</button>}
          </p>}
          {post.status === 'changes_requested' && <p className="muted small">Saving sends it back to the student for approval.</p>}
        </fieldset>
      </Form>

      {post.id != null && edit && <div className="actions" style={{ marginTop: 12 }}>
        {post.status === 'failed' && <Form action={`/admin/posts/${post.id}/retry`}><button>Retry scheduling</button></Form>}
        {post.status === 'draft' && <Form action={`/admin/posts/${post.id}/delete`} confirm="Delete this draft?"><button className="danger sm">Delete draft</button></Form>}
      </div>}

      {post.id != null && <>
        <h2 id="comments">Conversation with the student</h2>
        {!data.comments.length && <p>No messages yet.</p>}
        <ul className="thread">
          {data.comments.map((c, i) => (
            <li key={i} className={c.role !== 'student' ? 'team' : undefined}>
              <strong>{c.name}</strong> <span className="muted small">{fmt(c.created_at, 'd MMM HH:mm')}</span>
              <div style={{ whiteSpace: 'pre-wrap' }}>{c.body}</div></li>
          ))}
        </ul>
        {edit && <Form action={`/admin/posts/${post.id}/comment`} onDone={resetOnOk}>
          <label htmlFor="cbody">Reply</label><textarea id="cbody" name="body" required maxLength={2000} />
          <p><button className="ghost">Send</button></p>
        </Form>}

        <h2>Versions</h2>
        {data.versions.map((v, i) => (
          <details key={i} open={i === 0 || undefined}>
            <summary>{fmt(v.created_at, 'd MMM HH:mm') + ' by ' + (v.name || 'unknown') + (i === 0 ? ' (current)' : '')}</summary>
            <div className="post-body">{v.body}</div>
          </details>
        ))}
      </>}
    </main>
  )
}
