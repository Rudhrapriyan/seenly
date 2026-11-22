// app/profile.html
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Form, fmt } from '../../api.jsx'
import { Flash, Head } from '../../components.jsx'
import { SyncPush } from '../../push.js'

export const path = '/app/profile'

const ACCEPT = '.pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document'
const PUSH = { on: 'On', off: 'Off', blocked: 'Blocked in your browser settings', 'needs-install': 'Off: add Sync to your Home Screen first', unsupported: 'Not supported in this browser' }

export default function Profile({ data }) {
  const { student: s, today } = data
  const pro = s.segment === 'professional'
  const [push, setPush] = useState('checking…')
  useEffect(() => { SyncPush.state().then(st => setPush(PUSH[st])) }, [])
  const reset = (res, form) => res.redirect && form.reset()
  return (
    <main id="main" className="wrap" style={{ maxWidth: 640 }}>
      <Head title="Profile | Sync" desc="Your profile" />
      <h1>Profile</h1>
      <Flash />
      <Form action="/app/profile" className="panel" onDone={(res, f) => res.redirect && (f.elements.linkedinPassword.value = '')}>
        <p><strong>{s.name}</strong><br /><span className="muted">{s.email}</span></p>
        <label htmlFor="phone">Phone (WhatsApp)</label><input id="phone" name="phone" defaultValue={s.phone || ''} required inputMode="tel" />
        {pro && <>
          <label htmlFor="jobTitle">Role</label><input id="jobTitle" name="jobTitle" defaultValue={s.job_title || ''} maxLength={150} />
          <div className="grid2">
            <div><label htmlFor="company">Company</label><input id="company" name="company" defaultValue={s.company || ''} maxLength={150} /></div>
            <div><label htmlFor="experience">Experience</label><input id="experience" name="experience" defaultValue={s.experience || ''} maxLength={20} placeholder="e.g. 3-5 years" /></div>
          </div>
        </>}
        {!pro && <>
          <label htmlFor="college">College</label><input id="college" name="college" defaultValue={s.college || ''} maxLength={150} />
          <div className="grid2">
            <div><label htmlFor="year">Year</label><input id="year" name="year" defaultValue={s.year || ''} maxLength={10} /></div>
            <div><label htmlFor="branch">Branch</label><input id="branch" name="branch" defaultValue={s.branch || ''} maxLength={100} /></div>
          </div>
        </>}
        <label htmlFor="dob">Date of birth</label><input id="dob" name="dob" type="date" defaultValue={s.dob || ''} min="1930-01-01" max={today} />
        <p className="hint">Optional. So we can wish you on your birthday.</p>
        <h2 style={{ fontSize: '1.05rem' }}>LinkedIn login</h2>
        <label htmlFor="linkedinEmail">LinkedIn email</label><input id="linkedinEmail" name="linkedinEmail" type="email" defaultValue={s.linkedin_email || ''} maxLength={150} autoComplete="off" />
        <label htmlFor="linkedinPassword">LinkedIn password</label><input id="linkedinPassword" name="linkedinPassword" type="password" maxLength={200} autoComplete="new-password"
          placeholder={s.has_linkedin_password ? 'Saved. Leave blank to keep it' : ''} />
        <p className="hint">Stored encrypted. Only the Sync team can see it.</p>
        <p className="actions"><button>Save</button></p>
      </Form>
      {(s.linkedin_email != null || s.has_linkedin_password) && <Form action="/app/linkedin-login/remove" confirm="Remove your saved LinkedIn email and password from Sync?">
        <p><button className="ghost sm">Remove my saved LinkedIn login</button></p>
      </Form>}
      <h2 id="resume">Resume</h2>
      <div className="panel">
        {s.has_resume && <p style={{ marginTop: 0 }}>Saved: <a href="/api/app/resume" target="_blank" rel="noopener">{s.resume_name}</a>
          {' '}<span className="muted small">{'on ' + fmt(s.resume_at, 'd MMM yyyy') + (s.resume_updated_on != null ? ' · Last updated ' + fmt(s.resume_updated_on, 'd MMM yyyy') : '')}</span></p>}
        <Form action="/app/resume" encType="multipart/form-data" key={'r' + s.resume_name + s.resume_updated_on}>
          <label htmlFor="resume-file">{s.has_resume ? 'Replace it' : 'Upload your resume'}</label>
          <input id="resume-file" name="file" type="file" required={!s.has_resume} accept={ACCEPT} />
          <p className="hint">PDF or Word (.docx), up to 5 MB. Your writer uses it for your profile and posts.</p>
          <label htmlFor="resume-updated">Last updated on (optional)</label>
          <input id="resume-updated" name="updatedOn" type="date" min="1990-01-01" defaultValue={s.resume_updated_on || ''} max={today} />
          <p className="actions"><button className="ghost">Save</button></p>
        </Form>
        {s.has_resume && <Form action="/app/resume/remove" confirm="Remove your resume from Sync?">
          <p><button className="ghost sm">Remove my resume</button></p>
        </Form>}
      </div>

      <h2>Notifications</h2>
      <div className="panel">
        <p style={{ marginTop: 0 }}>On this device: <strong id="push-state">{push}</strong></p>
        <p className="hint">Get a pop-up when a post is ready for you, when we reply, and on festivals. Each phone or computer is turned on separately.</p>
        <p className="actions"><Link className="btn ghost sm" to="/notifications/setup">Notification settings</Link></p>
      </div>

      <h2>Automatic posting</h2>
      <Form action="/app/auto-approve" className="panel">
        <label className="check"><input type="checkbox" name="on" value="true" defaultChecked={!!s.auto_approve} />Post automatically if I don't reply before the deadline</label>
        <p className="hint">On: posts you don't reply to go out as planned. Off: only posts you approve go out. Asking for changes or leaving a message always puts a post on hold.</p>
        <p className="actions"><button className="ghost">Save</button></p>
      </Form>

      <h2>Change password</h2>
      <Form action="/app/password" className="panel" onDone={reset}>
        <label htmlFor="current">Current password</label><input id="current" name="current" type="password" required autoComplete="current-password" />
        <label htmlFor="password">New password</label><input id="password" name="password" type="password" required minLength={8} maxLength={72} autoComplete="new-password" />
        <label htmlFor="confirm">Type it again</label><input id="confirm" name="confirm" type="password" required minLength={8} maxLength={72} autoComplete="new-password" />
        <p><button className="ghost">Change password</button></p>
      </Form>
    </main>
  )
}
