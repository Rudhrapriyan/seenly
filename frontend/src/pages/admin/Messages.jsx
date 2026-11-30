// admin/messages.html
import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Form, fmt, useSession } from '../../api.jsx'
import { Flash, Head } from '../../components.jsx'

export const path = '/admin/messages'

const LOCAL = "yyyy-MM-dd'T'HH:mm"

function Birthday({ text }) {
  const [v, setV] = useState(text || '')
  return (
    <Form action="/admin/birthday-message" className="panel" id="birthday">
      <h3 style={{ marginTop: 0 }}>Birthday wish</h3>
      <p className="muted small">Sent at 8 AM on each client's birthday (once a year), in their chat, bell and email. <strong>{'{name}'}</strong> becomes their first name. Clients add their date of birth on their Profile; staff can add it on the client page.</p>
      <label htmlFor="birthday-body" className="sr">Birthday wish</label>
      <textarea id="birthday-body" name="body" required maxLength={500} defaultValue={text || ''} onChange={e => setV(e.target.value)} />
      <p className="hint" id="birthday-preview">{'Ravi would get: ' + v.split('{name}').join('Ravi')}</p>
      <p className="actions"><button className="sm">Save wish</button></p>
    </Form>
  )
}

export default function Messages({ data: d }) {
  const { me } = useSession()
  const nav = useNavigate()
  const ver = useMemo(() => JSON.stringify(d), [d])
  const { rows, students } = d
  return (
    <main id="main" className="wrap">
      <Head title="Messages | Sync" desc="Messages" />
      <h1>Messages</h1>
      <Flash />
      <form className="row" method="get" onSubmit={e => { e.preventDefault(); nav('/admin/messages/' + e.currentTarget.c.value) }}>
        <div className="grow"><label htmlFor="c">Open a chat with</label>
          <select id="c" name="c" required><option value="">Pick a client</option>
            {students.map(u => <option key={u.id} value={u.id}>{u.name}</option>)}</select></div>
        <button className="ghost">Open</button>
      </form>
      {!rows.length && <p className="panel muted" style={{ marginTop: 16 }}>No chats yet.</p>}
      {rows.length > 0 && <div className="table" style={{ marginTop: 16 }}><table>
        <thead><tr><th>Client</th><th>Last message</th><th>When</th><th>Seen</th></tr></thead>
        <tbody>{rows.map(r => <tr key={r.id}>
          <td><Link to={`/admin/messages/${r.id}`}>{r.name}</Link>{' '}
            {r.unread > 0 && <span className="st st-new">{r.unread + ' new'}</span>}</td>
          <td>{(r.from_client ? '' : 'You: ') + (r.body.length > 90 ? r.body.substring(0, 90) + '…' : r.body)}</td>
          <td>{fmt(r.created_at, 'd MMM, h:mm a')}</td>
          <td>{!r.from_client && <span className={'seen small' + (r.read_at == null ? ' no' : '')}>{r.read_at != null ? '✓✓ Seen' : '✓ Not seen yet'}</span>}
            {!!r.from_client && <span className="small muted">From them</span>}</td></tr>)}</tbody>
      </table></div>}

      {me.admin && <Form key={'b' + ver} action="/admin/messages/broadcast" className="panel" style={{ marginTop: 24 }}
        confirm="Send this to every client you picked? They each get an email too.">
        <h2 style={{ marginTop: 0 }}>Send a reminder to many clients</h2>
        <p className="muted small">Lands in each client's chat, their bell and their email.</p>
        <label htmlFor="audience">Who gets it</label>
        <select id="audience" name="audience">
          <option value="active">Clients with a plan running today</option>
          <option value="all">Every client who hasn't cancelled</option></select>
        <label htmlFor="broadcast-body">Message</label>
        <textarea id="broadcast-body" name="body" required maxLength={2000} placeholder="e.g. Placement season is here. Share your latest project or certificate in My wins so we can post about it this week." />
        <p className="actions"><button>Send to all</button></p>
      </Form>}

      {me.admin && <>
        <h2 id="scheduled">Messages to many clients</h2>
        <p className="muted small">Festival wishes and reminders, written ahead, go out on their own at the time you pick (checked every minute); change or delete them until then. Below them: what was sent and who has seen it.</p>
        <Form key={'n' + ver} action="/admin/scheduled" className="panel">
          <h3 style={{ marginTop: 0 }}>Schedule a new one</h3>
          <div className="grid2">
            <div><label htmlFor="new-send-at">Send on</label>
              <input id="new-send-at" name="sendAt" type="datetime-local" required defaultValue={fmt(d.tomorrow9, LOCAL)} /></div>
            <div><label htmlFor="new-audience">Who gets it</label>
              <select id="new-audience" name="audience"><option value="all">Every client who hasn't cancelled</option><option value="active">Clients with a plan running today</option></select></div>
          </div>
          <label htmlFor="new-body">Message</label>
          <textarea id="new-body" name="body" required maxLength={2000} placeholder="e.g. Happy Diwali from all of us at Sync! 🪔 May this year bring you the role you're working towards." />
          <p className="actions"><button>Schedule</button></p>
        </Form>

        <Birthday key={'bd' + ver} text={d.birthdayText} />

        {d.scheduled.map(m => m.sent_at == null
          ? <Form key={m.id + ver} action="/admin/scheduled" className="panel">
            <input type="hidden" name="id" value={m.id} />
            <p style={{ marginTop: 0 }}><span className="st st-scheduled">Scheduled</span>{' '}
              <span className="small muted">{'by ' + (m.author || 'someone removed')}</span></p>
            <div className="grid2">
              <div><label htmlFor={'at' + m.id}>Send on</label>
                <input id={'at' + m.id} name="sendAt" type="datetime-local" required defaultValue={fmt(m.send_at, LOCAL)} /></div>
              <div><label htmlFor={'aud' + m.id}>Who gets it</label>
                <select id={'aud' + m.id} name="audience" defaultValue={m.audience}>
                  <option value="all">Every client who hasn't cancelled</option>
                  <option value="active">Clients with a plan running today</option></select></div>
            </div>
            <label htmlFor={'msg' + m.id}>Message</label>
            <textarea id={'msg' + m.id} name="body" required maxLength={2000} defaultValue={m.body} />
            <div className="actions">
              <button className="sm">Save changes</button>
              <button className="danger sm" formAction={`/admin/scheduled/${m.id}/delete`} formNoValidate
                data-confirm="Delete this scheduled message? It won't be sent.">Delete</button>
            </div>
          </Form>
          : <div key={m.id} className="panel">
            <p style={{ marginTop: 0 }}><span className="st st-published">Sent</span>{' '}
              <span className="small muted">{fmt(m.sent_at, 'd MMM yyyy, h:mm a') + ' to ' + (m.sent_count || 0) + ' clients'}</span>{' '}
              <strong className="seen-count">{'Seen by ' + m.seen + ' of ' + (m.sent_count || 0)}</strong></p>
            <div style={{ whiteSpace: 'pre-wrap' }}>{m.body}</div>
            {m.recipients?.length > 0 && <details style={{ marginTop: 10 }}>
              <summary>Who has seen it</summary>
              <ul className="ruled small">
                {m.recipients.map(r => <li key={r.student_id}><Link to={`/admin/messages/${r.student_id}`}>{r.name}</Link>{' '}
                  <span className={'seen' + (r.read_at == null ? ' no' : '')}>{r.read_at != null ? '✓✓ Seen ' + fmt(r.read_at, 'd MMM, h:mm a') : '✓ Not seen yet'}</span></li>)}
              </ul>
            </details>}
          </div>)}
      </>}
    </main>
  )
}
