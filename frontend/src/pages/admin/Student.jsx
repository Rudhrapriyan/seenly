// admin/student.html
import { useEffect, useMemo, useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { Form, fmt, usePage, useSession } from '../../api.jsx'
import { Flash, Head, OnboardingFields, Status, Visits } from '../../components.jsx'
import { wa } from './Enquiries.jsx'

export const path = '/admin/students/:id'

/** fragments :: hist(list): a field's past values, newest first. The × buttons post through the "del" form. */
function Hist({ list, s, edit }) {
  if (!list) return null
  return (
    <ul className="hist">{list.map(c => <li key={c.id}>
      <span>{(c.old_value ?? '(empty)') + ' → ' + (c.new_value ?? '(empty)')}</span>
      <span className="muted">{(c.by_name ?? s.name) + ', ' + fmt(c.created_at, 'd MMM yyyy')}</span>
      {edit && <button form="del" className="x" formNoValidate formAction={`/admin/students/${s.id}/changes/${c.id}/delete`} aria-label="Delete this change">×</button>}
    </li>)}</ul>
  )
}

const resumeWhen = (s, days) => (s.resume_updated_on != null ? '· Last updated ' + fmt(s.resume_updated_on) + ' ' : '') + '· '
  + (days === 0 ? 'Uploaded today' : days === 1 ? 'Uploaded yesterday' : 'Uploaded ' + days + ' days ago')

const isImage = f => f.content_type !== 'application/pdf' && f.content_type !== 'image/heic'

