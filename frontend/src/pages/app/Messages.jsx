// app/messages.html (+ the chat-poll fragment: refresh every 3s while visible, keep the newest message in view)
import { useEffect, useRef } from 'react'
import { Form, fmt, usePoll } from '../../api.jsx'
import { Flash, Head } from '../../components.jsx'

export const path = '/app/messages'

export default function Messages({ data }) {
  const { thread } = data
  usePoll(3000)
  const box = useRef(null)
  const last = thread.length ? thread[thread.length - 1].id : 0
  useEffect(() => { if (box.current) box.current.scrollTop = box.current.scrollHeight }, [last])
  return (
    <main id="main" className="wrap" style={{ maxWidth: 720 }}>
      <Head title="Messages | Sync" desc="Chat with the Sync team" />
      <h1>Messages</h1>
      <p className="muted">Tell us what's new, ask for anything. Your writer and the Sync team reply here, usually within a day.</p>
      <Flash />
      <ul className="thread chat" id="chat" aria-live="polite" ref={box}>
        {!thread.length && <li className="muted">No messages yet. Say hi!</li>}
        {thread.map(m => (
          <li key={m.id} className={m.from_client ? 'mine' : 'team'}>
            <span className="who">{m.from_client ? 'You' : m.sender != null ? m.sender + ', Sync' : 'Team Sync'}</span>
            <span className="when">{fmt(m.created_at, 'd MMM, h:mm a')}</span>
            <div style={{ whiteSpace: 'pre-wrap' }}>{m.body}</div>
          </li>
        ))}
      </ul>
      <Form action="/app/messages" id="new" onDone={(res, form) => res.redirect && form.reset()}>
        <label htmlFor="body" className="sr">Write a message</label>
        <textarea id="body" name="body" required maxLength={2000} style={{ minHeight: 80 }} placeholder="Write a message" />
        <p className="actions"><button>Send</button></p>
      </Form>
    </main>
  )
}
