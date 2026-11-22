// app/onboarding.html
import { useRef, useState } from 'react'
import { Form, fmt, getJson } from '../../api.jsx'
import { Flash, Head, OnboardingFields } from '../../components.jsx'

export const path = '/app/onboarding'

const ACCEPT = '.pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document'

const FIELDS = { projects: 'Projects', internships: 'Work and internships', achievements: 'Wins', skills: 'Skills', linkedin_url: 'LinkedIn profile URL' }

export default function Onboarding({ data }) {
  const { student: s, answers, goals, resumeDays, resumeAge, today } = data
  const uploaded = resumeDays === 0 ? 'Uploaded today' : resumeDays === 1 ? 'Uploaded yesterday' : 'Uploaded ' + resumeDays + ' days ago'
  const about = useRef(null)
  const [note, setNote] = useState('')
  const fill = async () => {
    if (!window.confirm('Read your saved resume and fill in the answers below?')) return
    setNote('Reading your resume…')
    try {
      const { body } = await getJson('/api/app/resume/details')
      if (!body.fields) return setNote(body.error || 'Something went wrong. Please try again.')
      const filled = [], missing = []
      for (const [name, label] of Object.entries(FIELDS)) {
        const box = about.current.querySelector(`[name="${name}"]`), value = body.fields[name]
        if (!value) { if (!box.value.trim()) missing.push(label); continue }
        if (box.value.trim() && box.value.trim() !== value &&
            !window.confirm(`Replace what you wrote in "${label}" with this from your resume?\n\n${value.slice(0, 300)}`)) continue
        box.value = value
        filled.push(label)
      }
      setNote((filled.length ? `Filled: ${filled.join(', ')}. Check them, then click Save below.` : 'Nothing was changed.') +
        (missing.length ? ` Still needed from you: ${missing.join(', ')}.` : ''))
    } catch {
      setNote('Could not read your resume. Please try again.')
    }
  }
  return (
    <main id="main" className="wrap" style={{ maxWidth: 760 }}>
      <Head title="About you | Sync" desc="Tell us about your work" />
      <h1>About you</h1>
      <p className="lead">This is what we write from. More detail means posts that sound like you. You can come back and update it any time.</p>
      <Flash />
      <section className="panel" id="resume">
        <h2 style={{ marginTop: 0 }}>Resume</h2>
        {s.has_resume && <p><a href="/api/app/resume" target="_blank" rel="noopener">{s.resume_name}</a>
          {' '}<span className="muted small">{(s.resume_updated_on != null ? '· Last updated ' + fmt(s.resume_updated_on, 'd MMM yyyy') + ' ' : '') + '· ' + uploaded}</span></p>}
        {resumeAge != null && resumeAge >= 90 && <p className="hint">It's over 3 months old. Upload a fresh one if anything has changed.</p>}
        {!s.has_resume && <p className="muted">No resume yet. It helps your writer get the details right.</p>}
        <Form action="/app/resume" encType="multipart/form-data" className="row" key={'r' + s.resume_name + s.resume_updated_on}>
          <input type="hidden" name="back" value="onboarding" />
          <div className="grow"><label htmlFor="resume-file">{s.has_resume ? 'Replace it' : 'Attach your resume'}</label>
            <input id="resume-file" name="file" type="file" required={!s.has_resume} accept={ACCEPT} /></div>
          <div><label htmlFor="resume-updated">Last updated on (optional)</label>
            <input id="resume-updated" name="updatedOn" type="date" min="1990-01-01" defaultValue={s.resume_updated_on || ''} max={today} /></div>
          <button className="ghost sm">Save</button>
        </Form>
        <p className="hint">PDF or Word (.docx), up to 5 MB.</p>
        {s.has_resume && <p><button type="button" className="ghost sm" onClick={fill}>Fill my details from resume</button></p>}
        {note && <p className="hint" role="status">{note}</p>}
      </section>
      <div ref={about}><Form action="/app/onboarding" className="panel">
        <OnboardingFields answers={answers} goals={goals} professional={s.segment === 'professional'} />
        <label htmlFor="linkedin_url">Your LinkedIn profile URL</label>
        <input id="linkedin_url" name="linkedin_url" type="url" defaultValue={s.linkedin_url || ''} placeholder="https://www.linkedin.com/in/your-name" />
        <p className="actions"><button>Save</button></p>
      </Form></div>
    </main>
  )
}
