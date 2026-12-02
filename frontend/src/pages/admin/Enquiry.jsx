// admin/enquiry.html
import { Link } from 'react-router-dom'
import { Form, fmt, useSession } from '../../api.jsx'
import { Flash, Head, Status, Visits } from '../../components.jsx'
import { wa } from './Enquiries.jsx'

export const path = '/admin/enquiries/:id'

const clear = (res, f) => res?.redirect && f.reset()

export default function Enquiry({ data: { e, notes, visits } }) {
  const { can } = useSession()
  const pro = e.segment === 'professional'
  return (
    <main id="main" className="wrap">
      <Head title="Enquiry | Sync" desc="Enquiry" />
      <p className="crumb"><Link to="/admin/enquiries">Enquiries</Link></p>
      <h1>{e.name}</h1>
      <Flash />
      <div className="panel">
        <p><Status s={e.status} /> <span className="muted">{' received ' + fmt(e.created_at, 'd MMM yyyy, HH:mm')}</span></p>
        <p><a href={'tel:' + e.phone}>{e.phone}</a> · <a href={wa(e.phone)}>WhatsApp</a> · <a href={'mailto:' + e.email}>{e.email}</a></p>
        <p><span className="st st-new">{pro ? 'Working professional' : 'Student'}</span>{' '}
          {pro ? <span>{`${e.job_title || '-'} at ${e.company || '-'}, ${e.experience || '?'} experience`}</span>
            : <span>{`${e.college || '-'}, year ${e.year || '?'}, ${e.branch || '-'}`}</span>}</p>
        <p>LinkedIn: {e.linkedin_status === 'new' && <strong>Starting from scratch (needs profile setup)</strong>}
          {e.linkedin_status !== 'new' && e.linkedin_url != null &&
            <a href={e.linkedin_url.startsWith('http') ? e.linkedin_url : 'https://' + e.linkedin_url} rel="noopener noreferrer" target="_blank">{e.linkedin_url}</a>}
          {e.linkedin_status !== 'new' && e.linkedin_url == null && <span>Has an account, no link given</span>}</p>
        <p>Plan: <strong>{e.plan || 'not sure'}</strong> · Referral code: <strong>{e.referral_code || '-'}</strong></p>
        <p style={{ whiteSpace: 'pre-wrap' }}>{e.message}</p>
        {e.student_id && <p><Link to={`/admin/students/${e.student_id}`}>Open student</Link>
          {e.resume_name != null && <> · <a href={`/api/admin/students/${e.student_id}/resume`} target="_blank" rel="noopener">Resume</a></>}</p>}
      </div>

      <Visits heading="On the site before they wrote" visits={visits} />

      {can.enquiries === 'edit' && <Form key={e.status + e.follow_up_on} action={`/admin/enquiries/${e.id}`} className="panel" style={{ marginTop: 16 }}>
        <h2 style={{ marginTop: 0 }}>Track</h2>
        <div className="grid2">
          <div><label htmlFor="status">Status</label>
            <select id="status" name="status" defaultValue={e.status}>{['new', 'contacted', 'converted', 'lost'].map(s => <option key={s} value={s}>{s}</option>)}</select></div>
          <div><label htmlFor="followUpOn">Follow up on</label><input id="followUpOn" name="followUpOn" type="date" defaultValue={e.follow_up_on || ''} /></div>
        </div>
        <p><button>Save</button></p>
      </Form>}

      <section className="panel" id="notes" style={{ marginTop: 16 }}>
        <h2>Notes</h2>
        {can.enquiries === 'edit' && <Form action={`/admin/enquiries/${e.id}/notes`} onDone={clear}>
          <label htmlFor="note">Add a note</label>
          <textarea id="note" name="body" required maxLength={4000} style={{ minHeight: 90 }} placeholder="Called, asked about the 6-month plan, call back Friday..." />
          <p className="actions"><button className="sm">Save note</button></p>
        </Form>}
        {!notes.length && <p className="muted">No notes yet.</p>}
        <ul className="tl">{notes.map(n => <li className="note" key={n.id}>
          <div><span className="who">{n.author}</span> <span className="when">{fmt(n.created_at, 'd MMM yyyy, h:mm a')}</span></div>
          <div className="tlb">{n.body}</div></li>)}</ul>
      </section>

      {e.student_id == null && can.students === 'edit' && <Form action={`/admin/enquiries/${e.id}/convert`} className="panel" style={{ marginTop: 16 }}>
        <h2 style={{ marginTop: 0 }}>Convert to client</h2>
        <p className="muted small">Check the details. The student gets a login email when you record their first payment.</p>
        <div className="grid2">
          <div><label htmlFor="c-name">Name</label><input id="c-name" name="name" defaultValue={e.name} required /></div>
          <div><label htmlFor="c-email">Email</label><input id="c-email" name="email" type="email" defaultValue={e.email} required /></div>
          <div><label htmlFor="c-phone">Phone</label><input id="c-phone" name="phone" defaultValue={e.phone} required /></div>
          <div><label htmlFor="c-college">College</label><input id="c-college" name="college" defaultValue={e.college || ''} /></div>
          <div><label htmlFor="c-year">Year</label><input id="c-year" name="year" defaultValue={e.year || ''} /></div>
          <div><label htmlFor="c-branch">Branch</label><input id="c-branch" name="branch" defaultValue={e.branch || ''} /></div>
          <div><label htmlFor="c-ref">Referral code</label><input id="c-ref" name="referralCode" defaultValue={e.referral_code || ''} /></div>
          <div><label htmlFor="c-seg">Client type</label><select id="c-seg" name="segment" defaultValue={pro ? 'professional' : 'student'}>
            <option value="student">Student</option><option value="professional">Working professional</option></select></div>
          <div><label htmlFor="c-title">Role</label><input id="c-title" name="jobTitle" defaultValue={e.job_title || ''} /></div>
          <div><label htmlFor="c-company">Company</label><input id="c-company" name="company" defaultValue={e.company || ''} /></div>
          <div><label htmlFor="c-exp">Experience</label><input id="c-exp" name="experience" defaultValue={e.experience || ''} /></div>
          <div><label htmlFor="c-li">LinkedIn</label><select id="c-li" name="linkedinStatus" defaultValue={e.linkedin_status === 'new' ? 'new' : 'has_account'}>
            <option value="has_account">Has an account</option><option value="new">Starting from scratch</option></select></div>
          <input type="hidden" name="linkedinUrl" value={e.linkedin_url || ''} />
        </div>
        <p><button>Convert</button></p>
      </Form>}
    </main>
  )
}
