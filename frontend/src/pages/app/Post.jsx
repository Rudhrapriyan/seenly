// app/post.html
import { useEffect } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Form, fmt, useSession } from '../../api.jsx'
import { Flash, Head, Status } from '../../components.jsx'

export const path = '/app/posts/:id'

export default function Post({ data }) {
  const { post, comments } = data
  const { me } = useSession()
  const name = me?.name || ''
  const reset = (res, form) => res.redirect && form.reset()
  const { hash } = useLocation()
  useEffect(() => { if (hash) document.getElementById(hash.slice(1))?.scrollIntoView() }, [hash])  // "Read and reply" → #feedback
  return (
    <main id="main" className="wrap" style={{ maxWidth: 820 }}>
      <Head title="Post | Sync" desc="Your post" />
      <p className="crumb"><Link to="/app/calendar">My posts</Link></p>
      <h1>{post.title}</h1>
      <Flash />
      <p>
        <Status s={post.status} student />
        {post.scheduled_at && <span className="muted">{' Planned for ' + fmt(post.scheduled_at, 'EEEE d MMMM, h:mm a')}</span>}
      </p>
      {post.status === 'pending_approval' && post.auto_approve_at != null && <p className="flash wait">
        {'Reply by ' + fmt(post.auto_approve_at, 'EEEE d MMMM, h:mm a') + ". If you don't, it goes out as planned. Any comment or change request puts it on hold."}</p>}
      {post.status === 'failed' && <p className="flash error">Posting is delayed, our team is on it. You don't need to do anything.</p>}
      {post.approved_via === 'auto' && <p className="flash ok">This went out automatically because we didn't hear back in time.</p>}

      {/* The post as it will read in their LinkedIn feed */}
      <article className="feedpost preview" aria-label="Your post, as it will look on LinkedIn">
        <div className="fp-head">
          <div className="fp-av" aria-hidden="true">{name.slice(0, 1).toUpperCase()}</div>
          <div><div className="fp-name">{name}</div>
            <div className="fp-meta">{post.scheduled_at != null ? fmt(post.scheduled_at, 'EEE d MMM, h:mm a') : 'Not scheduled yet'}</div></div>
        </div>
        <div className="fp-body">{post.body}</div>
        {post.image_path && <img src={post.image_path} alt="Image that goes with this post" loading="lazy" width="640" />}
      </article>

      {(post.status === 'pending_approval' || post.status === 'changes_requested') && <div className="panel" id="feedback" style={{ marginTop: 16 }}>
        {post.status === 'changes_requested' && <p className="muted">We're working on your changes. Happy with it as it is? You can still approve it.</p>}
        <Form action={`/app/posts/${post.id}/approve`}><button className="go">Approve this post</button></Form>
        {post.status === 'pending_approval' && <Form action={`/app/posts/${post.id}/changes`} style={{ marginTop: 16 }}>
          <label htmlFor="feedback-text">Or tell us what to change</label>
          <textarea id="feedback-text" name="feedback" required maxLength={2000} placeholder="e.g. Mention my teammate Arjun, and make the opening less formal." />
          <p className="actions"><button className="ghost">Send changes</button></p>
        </Form>}
      </div>}

      <h2 id="comments">Messages</h2>
      {!comments.length && <p className="muted">No messages yet.</p>}
      <ul className="thread">
        {comments.map((c, i) => (
          <li key={i} className={c.role !== 'student' ? 'team' : undefined}>
            <span className="who">{c.role === 'student' ? 'You' : c.name + ', Sync'}</span>
            <span className="when">{fmt(c.created_at, 'd MMM, h:mm a')}</span>
            <div style={{ whiteSpace: 'pre-wrap' }}>{c.body}</div>
          </li>
        ))}
      </ul>
      <Form action={`/app/posts/${post.id}/comment`} onDone={reset}>
        <label htmlFor="body">Write a message</label>
        <textarea id="body" name="body" required maxLength={2000} />
        {post.status === 'pending_approval' && <p className="hint">A message also puts the post on hold until we've replied.</p>}
        <p className="actions"><button className="ghost">Send message</button></p>
      </Form>
    </main>
  )
}
