// public/enquire.html. EnquiryForm is the template's "form" fragment, also used on Home and Try.
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Form, usePage } from '../../api.jsx'
import { Head } from '../../components.jsx'

export const path = '/enquire'

const YEARS = ['1', '2', '3', '4', '5']
const EXPERIENCE = ['0-2 years', '3-5 years', '6-10 years', '10+ years']
const nth = y => y + (y === '1' ? 'st' : y === '2' ? 'nd' : y === '3' ? 'rd' : 'th') + ' year'

export function EnquiryForm({ form, plans }) {
  const { flash } = usePage()
  // Show only the fields that apply. The server ignores the ones that don't.
  const [seg, setSeg] = useState(form.segment === 'professional' ? 'professional' : 'student')
  const [li, setLi] = useState(form.linkedinStatus === 'new' ? 'new' : 'has_account')
  const hide = k => k !== seg && k !== li
  const onChange = e => {
    const f = e.currentTarget
    setSeg(f.querySelector('[name=segment]:checked').value)
    setLi(f.querySelector('[name=linkedinStatus]:checked').value)
  }
  return (
    <Form className="card" action="/enquire" id="enquiry-form" onChange={onChange}>
      {flash?.error && <p className="flash error" role="alert">{flash.error}</p>}
      <div className="grid2">
        <div><label htmlFor="name">Name</label><input id="name" name="name" defaultValue={form.name} required maxLength={100} autoComplete="name" /></div>
        <div><label htmlFor="phone">WhatsApp number</label><input id="phone" name="phone" defaultValue={form.phone} required inputMode="tel" autoComplete="tel" maxLength={20} /></div>
      </div>
      <label htmlFor="email">Email</label><input id="email" name="email" type="email" defaultValue={form.email} required maxLength={150} autoComplete="email" />

      <fieldset className="choice">
        <legend>I am</legend>
        <label className="check"><input type="radio" name="segment" value="student" defaultChecked={form.segment !== 'professional'} />A college student</label>
        <label className="check"><input type="radio" name="segment" value="professional" defaultChecked={form.segment === 'professional'} />A working professional</label>
      </fieldset>

      <div className="grid2" data-for="student" hidden={hide('student')}>
        <div><label htmlFor="college">College</label><input id="college" name="college" defaultValue={form.college} maxLength={150} /></div>
        <div><label htmlFor="year">Year</label>
          <select id="year" name="year" defaultValue={form.year || ''}>
            <option value="">Choose</option>
            {YEARS.map(y => <option key={y} value={y}>{nth(y)}</option>)}
          </select></div>
        <div><label htmlFor="branch">Branch</label><input id="branch" name="branch" defaultValue={form.branch} maxLength={100} placeholder="CSE, ECE, Mech..." /></div>
      </div>
      <div className="grid2" data-for="professional" hidden={hide('professional')}>
        <div><label htmlFor="jobTitle">Role</label><input id="jobTitle" name="jobTitle" defaultValue={form.jobTitle} maxLength={150} placeholder="Backend developer, analyst..." /></div>
        <div><label htmlFor="company">Company</label><input id="company" name="company" defaultValue={form.company} maxLength={150} autoComplete="organization" /></div>
        <div><label htmlFor="experience">Experience</label>
          <select id="experience" name="experience" defaultValue={form.experience || ''}>
            <option value="">Choose</option>
            {EXPERIENCE.map(x => <option key={x} value={x}>{x}</option>)}
          </select></div>
      </div>

      <fieldset className="choice">
        <legend>LinkedIn</legend>
        <label className="check"><input type="radio" name="linkedinStatus" value="has_account" defaultChecked={form.linkedinStatus !== 'new'} />I have an account</label>
        <label className="check"><input type="radio" name="linkedinStatus" value="new" defaultChecked={form.linkedinStatus === 'new'} />I'm starting from scratch</label>
      </fieldset>
      <div data-for="has_account" hidden={hide('has_account')}>
        <label htmlFor="linkedinUrl">Your LinkedIn profile link (optional)</label>
        <input id="linkedinUrl" name="linkedinUrl" defaultValue={form.linkedinUrl} maxLength={255} placeholder="linkedin.com/in/your-name" inputMode="url" />
        <p className="hint">Just the link. You'll connect your account later.</p>
      </div>
      <p className="hint" data-for="new" hidden={hide('new')}>No problem. On the call you create the account on your own phone, and we write your whole profile with you.</p>

      <div className="grid2">
        <div><label htmlFor="planId">Plan you're interested in</label>
          <select id="planId" name="planId" defaultValue={form.planId ?? ''}>
            <option value="">Not sure yet</option>
            {plans.filter(p => !p.sold_out).map(p => <option key={p.id} value={p.id}>{`${p.name} (₹${p.now_price})`}</option>)}
          </select></div>
        <div><label htmlFor="referralCode">Referral code (optional)</label><input id="referralCode" name="referralCode" defaultValue={form.referralCode} maxLength={30} placeholder="e.g. RAVI4821" /></div>
      </div>
      <label htmlFor="message">Anything we should know?</label>
      <textarea id="message" name="message" maxLength={2000} defaultValue={form.message} placeholder="What you've built or done, and what you want people to notice" />
      <div className="hp" aria-hidden="true"><label htmlFor="website">Leave this empty</label><input id="website" name="website" tabIndex={-1} autoComplete="off" /></div>
      <p style={{ marginTop: 16 }}><button type="submit" className="hl">Send my details</button></p>
      <p className="small">A member of our team will contact you within a day, by call or WhatsApp.</p>
      <p className="muted small">We use these details only to contact you about Sync. See our <Link to="/privacy">privacy policy</Link>.</p>
    </Form>
  )
}

export default function Enquire({ data }) {
  const [q] = useSearchParams()
  return (
    <main id="main" className="wrap page">
      <Head title="Talk to us | Sync" desc="Students and working professionals: tell us about yourself. We call or WhatsApp you within a day to get your LinkedIn going." index jsonLd={data.jsonLd} />
      <h1>Talk to us</h1>
      {q.has('sent') ? (
        <div className="flash ok" role="status">
          Thanks! We've got your details. A member of our team will call or WhatsApp you within a day.
        </div>
      ) : (<>
        <p className="lead">Leave your details. A member of our team will call or WhatsApp you within a day to understand your work and pick a plan.</p>
        <EnquiryForm form={data.form} plans={data.plans} />
      </>)}
    </main>
  )
}
