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

