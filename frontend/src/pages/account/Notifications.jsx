// notifications.html
import { Link } from 'react-router-dom'
import { Form, fmt, useSession } from '../../api.jsx'
import { Head } from '../../components.jsx'

export const path = '/notifications'

export default function Notifications({ data }) {
  const { unread } = useSession()
  const { items } = data
  return (
    <main id="main" className="wrap">
      <Head title="Updates | Sync" desc="Your updates" />
      <h1>Updates</h1>
      <p><Link to="/notifications/setup">Notification settings</Link>: get these as pop-ups on your phone or computer.</p>
      {unread > 0 && <Form action="/notifications/read"><button className="ghost sm">Mark all as read</button></Form>}
      {items.length === 0 && <p>Nothing yet.</p>}
      <ul className="thread">
        {items.map(n => (
          <li key={n.id} className={n.read_at == null ? 'team' : ''}>
            {n.link ? <Link to={n.link}>{n.message}</Link> : <span>{n.message}</span>}
            <div className="muted small">{fmt(n.created_at, 'd MMM, HH:mm')}</div>
          </li>
        ))}
      </ul>
    </main>
  )
}
