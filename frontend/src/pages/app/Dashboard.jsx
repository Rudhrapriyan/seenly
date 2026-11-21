// app/dashboard.html
import { Fragment, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Form, fmt } from '../../api.jsx'
import { Flash, Head, Status } from '../../components.jsx'
import { Progress } from './Wins.jsx'

export const path = '/app'

export default function Dashboard({ data }) {
  const { student, plan, used, limit, next, pending, rewards, credit, refLink, linkedin, setupSteps, setupDone, stats, review, unreadChat } = data
  const [copied, setCopied] = useState(false)
  const [canShare, setCanShare] = useState(false)
  useEffect(() => setCanShare(!!navigator.share), [])
  const copy = () => navigator.clipboard.writeText(refLink).then(() => setCopied(true))
  const share = () => navigator.share({ title: 'Sync', text: 'Get ₹50 off your first month of LinkedIn posts', url: refLink })
  const stars = n => n + (n === 1 ? ' star' : ' stars')

  return (
    <main id="main" className="wrap">
      <Head title="Home | Sync" desc="Your Sync dashboard" />
      <h1>{'Hi ' + student.name.split(' ')[0]}</h1>
      <Flash />

      {linkedin !== 'connected' && student.linkedin_status !== 'new' && <p className="flash wait">
        <strong>Sync your LinkedIn and get more reach.</strong> We'll send you a link on WhatsApp during your onboarding call. Open it on your phone, log in to LinkedIn and approve.
      </p>}

      {student.linkedin_status === 'new' && <section className="panel" style={{ marginBottom: 16 }}>
        <h2>Setting up your LinkedIn</h2>
        <p className="muted">We do this together on the onboarding call. You create the account on your phone; we write the rest.</p>
        <ul className="ruled small">
          {setupSteps.map(([k, label]) => (
            <li key={k}><span className={setupDone[k] === true ? 'st st-published' : 'st st-draft'}>{setupDone[k] === true ? 'Done: ' : 'To do: '}</span> <span>{label}</span></li>
          ))}
        </ul>
      </section>}

      <Progress stats={stats} compact />

      <div className="stats">
        <div className="stat"><span className="k">Plan</span><span className="v">{plan ? plan.name : 'None'}</span>
          {plan ? <span className="small muted">{'Renews ' + fmt(plan.ends_on, 'd MMM yyyy')}</span>
            : <span className="small muted">Talk to us to start or renew.</span>}</div>
        <div className="stat"><span className="k">Posts this month</span><span className="v num">{used + ' / ' + limit}</span>
          {limit > 0 && <div className="meter"><i style={{ width: Math.floor(used * 100 / limit) + '%' }} /></div>}</div>
        <div className="stat"><span className="k">Next post</span>
          <span className="v" style={{ fontSize: '1.15rem' }}>{next ? fmt(next.scheduled_at, 'EEE d MMM, h:mm a') : 'Nothing scheduled'}</span></div>
      </div>

      <h2>Waiting for you</h2>
      {!pending.length && <p className="panel muted">Nothing to check right now. We'll email you when a new post is ready.</p>}
      <div className="queue">
        {pending.map(p => (
          <article key={p.id} className={'qpost' + (p.urgent ? ' urgent' : '')}>
            <div className="qhead">
              <Link className="qtitle" to={`/app/posts/${p.id}`}>{p.title}</Link>
              <Status s={p.status} student />
            </div>
            <div className="qbody">{p.body}</div>
            <div className="qfoot">
              {p.auto_approve_at != null && p.status === 'pending_approval' && <span className="deadline">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>
                <span>{'Reply by ' + fmt(p.auto_approve_at, 'EEE d MMM, h:mm a') + ' or it goes out as planned'}</span></span>}
              {p.auto_approve_at == null && p.status === 'pending_approval' && <span className="small muted">{'Planned for ' + fmt(p.scheduled_at, 'EEE d MMM, h:mm a')}</span>}
              {p.status === 'changes_requested' && <span className="small muted">We're making your changes. You can still approve it as it is.</span>}
              <div className="row">
                <Form action={`/app/posts/${p.id}/approve`}><button className="go sm">Approve</button></Form>
                <Link className="btn ghost sm" to={`/app/posts/${p.id}#feedback`}>Read and reply</Link>
              </div>
            </div>
          </article>
        ))}
      </div>

      <h2>Message us</h2>
      <Form action="/app/messages" className="panel">
        {unreadChat > 0 && <p style={{ marginTop: 0 }}><Link to="/app/messages"><strong>{unreadChat === 1 ? '1 new message from us' : unreadChat + ' new messages from us'}</strong></Link></p>}
        <label htmlFor="message">Need a plan, a change or help with anything?</label>
        <textarea id="message" name="body" required maxLength={2000} style={{ minHeight: 80 }} placeholder="Tell us what you need. We reply in Messages, usually within a day." />
        <p className="actions"><button className="sm">Send</button> <Link className="btn ghost sm" to="/app/messages">Open chat</Link></p>
      </Form>

      <h2 id="review">Tell others about Sync</h2>
      <Form action="/app/review" className="panel" key={review ? review.status + review.body : 'new'}>
        {review == null && <p className="small muted" style={{ marginTop: 0 }}>A few honest lines help other students and professionals decide. We show it on our site with your first name once the team has had a look.</p>}
        {review != null && <p className="small muted" style={{ marginTop: 0 }}>
          {review.status === 'approved' ? 'Your review is on our site. Thank you! Editing it sends it for a quick check again.'
            : review.status === 'pending' ? 'Thanks! The team will have a look before it goes on the site.' : 'Thanks for your review. You can update it any time.'}</p>}
        <fieldset className="stars">
          <legend>How would you rate Sync?</legend>
          {[5, 4, 3, 2, 1].map(n => (
            <Fragment key={n}>
              <input type="radio" name="rating" id={'star' + n} value={n} required defaultChecked={review != null ? review.rating === n : n === 5} />
              <label htmlFor={'star' + n} title={stars(n)}><span className="sr">{stars(n)}</span>★</label>
            </Fragment>
          ))}
        </fieldset>
        <label htmlFor="review-body">Your review</label>
        <textarea id="review-body" name="body" required minLength={20} maxLength={1000} style={{ minHeight: 80 }} defaultValue={review != null ? review.body : ''}
          placeholder="What changed for you since Sync started posting?" />
        <p className="actions"><button className="sm">{review == null ? 'Send review' : 'Update review'}</button></p>
      </Form>

      <h2>Invite friends</h2>
      <div className="panel share">
        <p style={{ margin: 0 }}>Your friend gets <strong>₹50 off</strong> their first month. When they stay 3 months, you get <strong>10% of their first 3 payments</strong> as credit.</p>
        <div className="share-link">
          <label htmlFor="reflink" className="sr">Your referral link</label>
          <input id="reflink" value={refLink} readOnly onClick={e => e.target.select()} />
          <button type="button" className="sm" id="copy-ref" onClick={copy}>{copied ? 'Copied' : 'Copy link'}</button>
        </div>
        <div className="share-btns">
          <a className="btn wa sm" target="_blank" rel="noopener" href={'https://wa.me/?text=' + encodeURIComponent('I get my LinkedIn posts written by Sync. Use my link for ₹50 off your first month: ' + refLink)}>Share on WhatsApp</a>
          <a className="btn ghost sm" target="_blank" rel="noopener" href={'https://www.linkedin.com/sharing/share-offsite/?url=' + encodeURIComponent(refLink)}>Share on LinkedIn</a>
          <button type="button" className="ghost sm" id="share-ref" hidden={!canShare} onClick={share}>More options</button>
        </div>
        <p className="small muted" style={{ margin: 0 }}>Your code is <strong>{student.ref_code}</strong> if they'd rather type it.
          {' '}Link opened <strong>{student.ref_clicks}</strong> <span>{student.ref_clicks === 1 ? 'time' : 'times'}</span>.</p>
        <p className="small muted" style={{ margin: 0 }}>Earned so far: <strong>{'₹' + rewards}</strong>. Waiting for your next payment: <strong>{'₹' + credit}</strong>.</p>
      </div>
    </main>
  )
}
