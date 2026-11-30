// admin/thread.html (+ fragments :: chat-poll)
import { useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { Form, fmt, usePoll, useSession } from '../../api.jsx'
import { Flash, Head } from '../../components.jsx'

export const path = '/admin/messages/:id'

const clear = (res, f) => res?.redirect && f.reset()

export default function Thread({ data: { s, thread } }) {
  const { can } = useSession()
  const edit = can.students === 'edit'
  usePoll(3000)
  const box = useRef(null)
  const last = thread.length ? thread[thread.length - 1].id + ':' + thread[thread.length - 1].read_at : ''
  useEffect(() => { if (box.current) box.current.scrollTop = box.current.scrollHeight }, [last])
  return (
    <main id="main" className="wrap" style={{ maxWidth: 720 }}>
      <Head title="Chat | Sync" desc="Chat" />
      <p className="crumb"><Link to="/admin/messages">Messages</Link> · <Link to={`/admin/students/${s.id}`}>Client page</Link></p>
      <h1>{s.name}</h1>
      <p className="muted">{s.phone}</p>
      <Flash />
      <ul className="thread chat" id="chat" aria-live="polite" ref={box}>
        {!thread.length && <li className="muted">No messages yet.</li>}
        {thread.map(m => <li key={m.id} className={m.from_client ? 'team' : 'mine'}>
          <span className="who">{m.from_client ? s.name : (m.sender != null ? m.sender : 'Sync (automatic)')}</span>{' '}
          <span className="when">{fmt(m.created_at, 'd MMM, h:mm a')}</span>
          <div style={{ whiteSpace: 'pre-wrap' }}>{m.body}</div>
          {/* "Seen" = the client opened their chat after this arrived (in the app, or by tapping the notification). */}
          {!m.from_client && <div className={'ticks' + (m.read_at != null ? ' read' : '')}
            title={m.read_at != null ? 'Seen ' + fmt(m.read_at, 'd MMM, h:mm a') : 'Not seen yet'}>{m.read_at != null ? '✓✓' : '✓'}</div>}
        </li>)}
      </ul>
      {edit && <Form action={`/admin/messages/${s.id}`} id="new" onDone={clear}>
        <label htmlFor="body" className="sr">Reply</label>
        <textarea id="body" name="body" required maxLength={2000} style={{ minHeight: 80 }} placeholder="Reply. They get it in the app, the bell and by email." />
        <p className="actions"><button>Send</button></p>
      </Form>}
      {edit && <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
        <Form action={`/admin/messages/${s.id}/unread`}><button className="ghost sm">Mark as unread</button></Form>
      </div>}
      {edit && <details className="panel" style={{ marginTop: 12 }} id="notes">
        <summary><strong>Add a note</strong> <span className="muted small">only the team sees it, on their client page</span></summary>
        <Form action={`/admin/students/${s.id}/notes`} onDone={clear}>
          <input type="hidden" name="from" value="chat" />
          <label htmlFor="note" className="sr">Note</label>
          <textarea id="note" name="body" required maxLength={2000} style={{ minHeight: 70 }} placeholder="e.g. Wants a post on their hackathon win next week" />
          <p className="actions"><button className="ghost">Save note</button> <Link to={`/admin/students/${s.id}#timeline`} className="small">All notes</Link></p>
        </Form>
      </details>}
    </main>
  )
}
