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

export default function Student({ data: d }) {
  const { s, history, scores, wins, winPosts, notes, activity, logPage, logOlder, subs, payments, posts, referrals, clicks, visits, pub } = d
  const { can } = useSession()
  const { flash } = usePage()
  const [q] = useSearchParams()
  const { hash } = useLocation()
  const edit = can.students === 'edit'
  const pro = s.segment === 'professional'
  const base = `/admin/students/${s.id}`
  // Forms show what's saved: a reload after any post remounts them with the new values (like the Java page reload).
  const ver = useMemo(() => JSON.stringify(d), [d])
  const [showPw, setShowPw] = useState(false)

  // Section tabs: one pane at a time. A link to anything inside a pane (#details, #setup...) opens that pane.
  const [pane, setPane] = useState('overview')
  useEffect(() => {
    const t = hash && document.getElementById(hash.slice(1))
    const p = t && t.closest('.pane')
    setPane(p ? p.id : 'overview')
    if (t && t !== p) setTimeout(() => t.scrollIntoView(), 0)
    else if (t) window.scrollTo(0, 0)
  }, [hash])
  const cur = id => (pane === id ? 'page' : undefined)

  return (
    <main id="main" className="wrap">
      <Head title="Student | Sync" desc="Student" />
      <p className="crumb"><Link to="/admin/students">Clients</Link></p>
      <h1>{s.name}</h1>
      <Flash />
      {q.has('new') && <p className="flash ok">Student added. Record their first payment to send the login invite.</p>}
      {s.cancelled_on && <p className="flash error">{'Cancelled on ' + s.cancelled_on + '. Post history is deleted 90 days later.'}</p>}

      <nav className="tabs jump" aria-label="Sections">
        <Link to="#overview" aria-current={cur('overview')}>Overview</Link><Link to="#plan" aria-current={cur('plan')}>Plan &amp; payments</Link>
        {posts && <Link to="#posts" aria-current={cur('posts')}>{'Posts (' + posts.length + ')'}</Link>}
        <Link to="#referrals" aria-current={cur('referrals')}>Referrals</Link><Link to="#onboarding" aria-current={cur('onboarding')}>About them</Link>
        <Link to={`/admin/messages/${s.id}`}>Chat</Link>
      </nav>

      <div className="pane" id="overview" hidden={pane !== 'overview'}>
        <div className="cols">
          <div>
            {/* Everything the client sent. They can't edit or delete, so every score they ever reported stays here. */}
            <section className="panel" id="wins">
              <h2>Wins &amp; scores</h2>
              {scores.length > 0 && <>
                <h3>Score history</h3>
                <div className="table" style={{ marginBottom: 16 }}><table>
                  <thead><tr><th>What</th><th>Every score sent, oldest first</th><th>Latest change</th></tr></thead>
                  <tbody>{scores.map(g => {
                    const { delta, up, unit } = g.latest
                    return <tr key={g.metric}>
                      <td>{g.metric}</td>
                      <td>{g.entries.map((e, i) => <span key={e.id} className="num">{i > 0 && ' → '}<strong>{e.display}</strong>{' '}
                        <span className="when">{'(' + fmt(e.created_at, 'd MMM yy') + ')'}</span></span>)}</td>
                      <td>{delta == null
                        ? <span className="muted">{g.entries.length === 1 ? 'First score' : 'Not comparable (one has no total)'}</span>
                        : <span className={'delta ' + (up > 0 ? 'up' : up < 0 ? 'down' : '')}>{(up > 0 ? '+' : up < 0 ? '-' : '') + delta + unit}</span>}</td>
                    </tr>
                  })}</tbody>
                </table></div>
              </>}
              {!wins.length && <p className="muted">Nothing shared yet.</p>}
              <ul className="wins">
                {wins.map(w => <li key={w.id} className={'win' + (w.status === 'sent' ? ' fresh' : '')}>
                  <div className="win-head">
                    <span className="tag soft">{w.kind_label}</span>
                    <span className={'st st-win-' + w.status}>{w.status === 'sent' ? 'New' : w.status === 'seen' ? 'Seen' : 'Used'}</span>
                  </div>
                  <b className="win-title">{w.title}</b>
                  <span className="when">{fmt(w.created_at, 'd MMM yyyy, h:mm a')}</span>
                  {w.display != null && <p className="win-score"><span>{w.metric}</span>: <strong className="num">{w.display}</strong></p>}
                  {w.note && <p className="win-note">{w.note}</p>}
                  {w.files.length > 0 && <div className="thumbs">
                    {w.files.map(f => <a key={f.id} href={`/api/admin/wins/files/${f.id}`} target="_blank" rel="noopener">
                      {isImage(f) ? <img src={`/api/admin/wins/files/${f.id}`} alt={f.name} loading="lazy" width="88" height="88" />
                        : <span className="filechip">{f.name}</span>}
                    </a>)}
                  </div>}
                  {w.post_id && <Link className="small" to={`/admin/posts/${w.post_id}`}>{'Used in: ' + w.post_title}</Link>}
                  {edit && <Form key={ver} action={`${base}/wins/${w.id}`} className="row">
                    <div className="grow"><label className="sr" htmlFor={'st' + w.id}>Status</label>
                      <select id={'st' + w.id} name="status" defaultValue={w.status}>
                        <option value="sent">New</option><option value="seen">Seen</option><option value="used">Used in a post</option></select></div>
                    {winPosts.length > 0 && <div className="grow"><label className="sr" htmlFor={'wp' + w.id}>Post</label>
                      <select id={'wp' + w.id} name="postId" defaultValue={w.post_id ?? ''}><option value="">Which post? (for Used)</option>
                        {winPosts.map(p => <option key={p.id} value={p.id}>{p.title}</option>)}</select></div>}
                    <button className="sm">Save</button>
                  </Form>}
                </li>)}
              </ul>
            </section>

            <section className="panel" id="timeline">
              <h2>Notes</h2>
              {edit && <Form key={ver} action={`${base}/notes`}>
                <label htmlFor="note">Add a note</label>
                <textarea id="note" name="body" required maxLength={4000} placeholder="Call summary, what they want, follow-ups..." style={{ minHeight: 90 }} />
                <p className="actions"><button className="sm">Save note</button></p>
              </Form>}
              {!notes.length && <p className="muted">No notes yet.</p>}
              <ul className="tl">
                {notes.map(n => <li key={n.id} className="note">
                  <div><span className="who">{n.actor}</span>{' '}
                    <span className="when">{fmt(n.created_at, 'd MMM yyyy, h:mm a')}</span>
                    {edit && <button form="del" className="x" formAction={`${base}/notes/${n.id}/delete`} data-confirm="Delete this note?" aria-label="Delete note">×</button>}</div>
                  <div className="tlb">{n.body}</div>
                </li>)}
              </ul>
              {!(activity.length === 0 && logPage === 0) && <details open={logPage > 0 || undefined} style={{ marginTop: 16 }}>
                <summary className="small">{logPage === 0 ? 'Activity log' : 'Activity log (page ' + (logPage + 1) + ')'}</summary>
                <ul className="tl">
                  {activity.map(t => <li key={t.id} className="activity">
                    <div><span className="who">{t.actor || 'System'}</span>{' '}
                      <span className="when">{fmt(t.created_at, 'd MMM yyyy, h:mm a')}</span></div>
                    <span>{t.label}</span>
                  </li>)}
                </ul>
                <p className="small">
                  {logPage > 0 && <Link to={`${base}?log=${logPage - 1}#timeline`}>Newer</Link>}{' '}
                  {logOlder && <Link to={`${base}?log=${logPage + 1}#timeline`}>Older</Link>}
                </p>
              </details>}
            </section>
          </div>

          <div>
            <section className="panel" id="details">
              <h2>Details</h2>
              <dl className="kv">
                <dt>Type</dt><dd>{pro ? 'Working professional' : 'Student'}</dd>
                <dt>Resume</dt><dd>
                  {s.resume_path != null && <><a href={`/api${base}/resume`} target="_blank" rel="noopener">{s.resume_name}</a>{' '}
                    <span className="muted small">{resumeWhen(s, d.resumeDays)}</span></>}
                  {s.resume_path == null && <span>Not uploaded</span>}</dd>
                <dt>LinkedIn password</dt><dd>
                  {d.linkedinPassword && <><code className="copy" hidden={!showPw}>{d.linkedinPassword}</code>
                    <button type="button" className="ghost sm" onClick={() => setShowPw(!showPw)}>Show</button></>}
                  {!d.linkedinPassword && <span>{s.linkedin_password_enc != null ? 'Saved' : 'Not given'}</span>}
                  <Hist list={history['LinkedIn password']} s={s} edit={edit} /><Hist list={history['LinkedIn login']} s={s} edit={edit} /></dd>
                <dt>Code</dt><dd>{s.ref_code}</dd>
                <dt>Referred by</dt><dd>{s.referred_name != null ? s.referred_name + ' (' + s.referred_code + ')' : '-'}</dd>
                <dt>Login</dt><dd>{!s.has_login ? 'No password yet' : !s.verified ? 'Signed up, email not confirmed' : 'Set up'}</dd>
                <dt>Last login</dt><dd>{s.last_login_at != null ? fmt(s.last_login_at, 'd MMM, h:mm a') + ' (' + s.login_count + ' total)' : 'Never'}</dd>
                <dt>Auto-posting</dt><dd>{s.auto_approve ? 'On' : 'Off: only approved posts go out'}</dd>
                <dt>Joined</dt><dd>{fmt(s.joined_at)}</dd>
              </dl>
              {d.resumeMissing && <p className="flash error">The resume file is missing on the server. Upload it again.</p>}
              {s.resume_path != null && !d.resumeMissing && <p style={{ marginBottom: 0 }}>Current resume: <a href={`/api${base}/resume`} target="_blank" rel="noopener">{s.resume_name}</a></p>}
              {edit && <Form key={ver} action={`${base}/resume`} encType="multipart/form-data" className="row">
                <div className="grow"><label htmlFor="resume">{s.resume_path != null ? 'Replace resume' : 'Upload resume'}</label>
                  <input id="resume" name="file" type="file" required accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" /></div>
                <button className="ghost sm">Upload</button>
              </Form>}
              {/* Team only: clients never see this text. */}
              <Form key={'rt' + ver} action={`${base}/resume-text`} id="resume-text" style={{ marginTop: 8 }}>
                <fieldset disabled={!edit}>
                  <label htmlFor="resumeText">Resume text <span className="muted small">(team only)</span></label>
                  <textarea id="resumeText" name="resumeText" maxLength={50000} style={{ minHeight: 140 }} defaultValue={s.resume_text || ''}
                    placeholder="Extract it from the resume, or paste it here" />
                  {edit && <p className="actions">
                    {s.resume_path != null && <button className="ghost sm" name="action" value="extract" formNoValidate
                      data-confirm={s.resume_text != null ? 'Replace the text in the box with a fresh copy from the resume?' : undefined}>Extract from resume</button>}{' '}
                    <button className="sm" name="action" value="save">Save text</button></p>}
                </fieldset>
              </Form>
              <Form key={'d' + ver} action={base} style={{ marginTop: 8 }}>
                <fieldset disabled={!edit}>
                  <label htmlFor="name">Name</label><input id="name" name="name" defaultValue={s.name} required /><Hist list={history['Name']} s={s} edit={edit} />
                  <label htmlFor="email">Email</label><input id="email" name="email" type="email" defaultValue={s.email} required /><Hist list={history['Email']} s={s} edit={edit} />
                  <label htmlFor="phone">Phone</label><input id="phone" name="phone" defaultValue={s.phone} required inputMode="tel" /><Hist list={history['Phone']} s={s} edit={edit} />
                  <label htmlFor="dob">Date of birth</label><input id="dob" name="dob" type="date" defaultValue={s.dob || ''} min="1930-01-01" /><Hist list={history['Date of birth']} s={s} edit={edit} />
                  <label htmlFor="segment">Client type</label>
                  <select id="segment" name="segment" defaultValue={s.segment}>
                    <option value="student">Student</option>
                    <option value="professional">Working professional</option></select>
                  <Hist list={history['Client type']} s={s} edit={edit} />
                  {pro ? <>
                    <label htmlFor="jobTitle">Role</label><input id="jobTitle" name="jobTitle" defaultValue={s.job_title || ''} /><Hist list={history['Role']} s={s} edit={edit} />
                    <div className="grid2">
                      <div><label htmlFor="company">Company</label><input id="company" name="company" defaultValue={s.company || ''} /><Hist list={history['Company']} s={s} edit={edit} /></div>
                      <div><label htmlFor="experience">Experience</label><input id="experience" name="experience" defaultValue={s.experience || ''} /><Hist list={history['Experience']} s={s} edit={edit} /></div>
                    </div>
                    <input type="hidden" name="college" value={s.college || ''} /><input type="hidden" name="year" value={s.year || ''} /><input type="hidden" name="branch" value={s.branch || ''} />
                  </> : <>
                    <label htmlFor="college">College</label><input id="college" name="college" defaultValue={s.college || ''} /><Hist list={history['College']} s={s} edit={edit} />
                    <div className="grid2">
                      <div><label htmlFor="year">Year</label><input id="year" name="year" defaultValue={s.year || ''} /><Hist list={history['Year']} s={s} edit={edit} /></div>
                      <div><label htmlFor="branch">Branch</label><input id="branch" name="branch" defaultValue={s.branch || ''} /><Hist list={history['Branch']} s={s} edit={edit} /></div>
                    </div>
                    <input type="hidden" name="company" value={s.company || ''} /><input type="hidden" name="jobTitle" value={s.job_title || ''} /><input type="hidden" name="experience" value={s.experience || ''} />
                  </>}
                  <label htmlFor="linkedinUrl">LinkedIn URL</label><input id="linkedinUrl" name="linkedinUrl" type="url" defaultValue={s.linkedin_url || ''} /><Hist list={history['LinkedIn URL']} s={s} edit={edit} />
                  <label htmlFor="linkedinStatus">LinkedIn account</label>
                  <select id="linkedinStatus" name="linkedinStatus" defaultValue={s.linkedin_status}>
                    <option value="has_account">Had an account</option>
                    <option value="new">Starting from scratch</option>
                    <option value="set_up">Profile set up by us</option></select>
                  <div className="grid2">
                    <div><label htmlFor="linkedinEmail">LinkedIn email</label><input id="linkedinEmail" name="linkedinEmail" type="email" maxLength={150} defaultValue={s.linkedin_email || ''} autoComplete="off" />
                      <Hist list={history['LinkedIn email']} s={s} edit={edit} /></div>
                    <div><label htmlFor="linkedinPassword">New LinkedIn password</label><input id="linkedinPassword" name="linkedinPassword" type="password" maxLength={200} autoComplete="new-password" placeholder="Leave blank to keep" /></div>
                  </div>
                  <label htmlFor="assignedStaffId">Assigned to</label><select id="assignedStaffId" name="assignedStaffId" defaultValue={s.assigned_staff_id ?? ''}><option value="">Nobody</option>
                    {d.staff.map(u => <option key={u.id} value={u.id}>{u.name}</option>)}</select>
                  {edit && <p className="actions"><button className="sm">Save details</button></p>}
                </fieldset>
              </Form>
              <Form id="del" action={`${base}/changes/clear`}>
                {edit && Object.keys(history).length > 0 && <button className="ghost sm" data-confirm="Delete every past change shown under the fields?">Clear all change history</button>}
              </Form>
              {edit && s.cancelled_on == null && <div className="actions">
                <Form action={`${base}/auto-approve`}>
                  <input type="hidden" name="on" value={String(!s.auto_approve)} />
                  <button className="ghost sm">{s.auto_approve ? 'Turn auto-posting off' : 'Turn auto-posting on'}</button></Form>
                <Form action={`${base}/invite`}><button className="ghost sm">Resend login invite</button></Form>
                <a className="btn ghost sm" href={wa(s.phone)}>WhatsApp</a>
                <Form action={`${base}/cancel`} confirm="Cancel this student? Scheduled posts are removed and the posting key is deleted.">
                  <button className="danger sm">Cancel student</button></Form>
              </div>}
            </section>

            {s.linkedin_status !== 'has_account' && <section className="panel" id="setup">
              <h2>LinkedIn profile setup</h2>
              <p className="muted small">They create the account themselves on their own phone. We write the profile with them.</p>
              <Form key={ver} action={`${base}/setup`}>
                <fieldset disabled={!edit}>
                  {d.setupSteps.map(([k, label]) => <label className="check" key={k}><input type="checkbox" name="done" value={k} defaultChecked={d.setupDone[k] === true} /><span>{label}</span></label>)}
                  {edit && <p className="actions"><button className="sm">Save progress</button></p>}
                </fieldset>
              </Form>
            </section>}
            {s.linkedin_status === 'has_account' && edit && <Form className="panel" action={`${base}/new-account`}>
              <input type="hidden" name="isNew" value="true" />
              <p className="small muted" style={{ margin: '0 0 8px' }}>No LinkedIn account yet?</p><button className="ghost sm">Start profile setup</button>
            </Form>}

            {pub && <section className="panel" id="publishing">
              <h2>Publishing</h2>
              <dl className="kv">
                <dt>Account email</dt><dd><code className="copy">{pub.login_email}</code>{' '}
                  <button type="button" className="ghost sm" onClick={e => { navigator.clipboard.writeText(pub.login_email); e.currentTarget.textContent = 'Copied' }}>Copy</button></dd>
                <dt>API key</dt><dd>{pub.provider_user_id != null ? 'Workspace account' : pub.api_key_last4 != null ? 'Set, ends in ' + pub.api_key_last4 : 'Not set'}</dd>
                <dt>LinkedIn</dt><dd><Status s={pub.linkedin_status} />
                  {pub.last_checked_at && <span className="when">{' checked ' + fmt(pub.last_checked_at, 'd MMM h:mm a')}</span>}</dd>
                <dt>This month</dt><dd className="num">{d.pubUsed + ' / ' + pub.monthly_quota + ' scheduled'}</dd>
              </dl>
              {flash?.connectUrl && <div className="flash ok">Send this Sync link to the client (works for 7 days):<br /><code className="copy">{flash.connectUrl}</code>
                <div className="actions"><a className="btn wa sm" target="_blank" rel="noopener"
                  href={wa(s.phone) + '?text=' + encodeURIComponent('Hi ' + s.name + ', here is your link to connect LinkedIn to Sync. Open it on your phone: ' + flash.connectUrl)}>Send on WhatsApp</a></div></div>}
              <div className="actions">
                <Form action={`${base}/publishing/connect`}><button className="sm">Generate connect link</button></Form>
                <Form action={`${base}/publishing/refresh`}><button className="ghost sm">Refresh status</button></Form>
              </div>
              <Form key={ver} action={`${base}/publishing/key`} className="row" style={{ marginTop: 12 }}>
                <div className="grow"><label htmlFor="apiKey">Replace API key</label><input id="apiKey" name="apiKey" type="password" autoComplete="off" required /></div>
                <button className="ghost sm">Save key</button>
              </Form>
            </section>}
          </div>
        </div>
      </div>

      <div className="pane" id="plan" hidden={pane !== 'plan'}>
        <h2>Plan</h2>
        <div className="table"><table>
          <thead><tr><th>Plan</th><th>From</th><th>To</th><th>Paid</th><th>Status</th></tr></thead>
          <tbody>{!subs.length && <tr><td className="empty" colSpan={5}>No plan yet.</td></tr>}
            {subs.map(x => <tr key={x.id}><td>{x.plan}</td><td className="nowrap">{fmt(x.starts_on)}</td><td className="nowrap">{fmt(x.ends_on)}</td>
              <td className="num">{'₹' + x.price_paid}</td><td><Status s={x.status} /></td></tr>)}</tbody>
        </table></div>

        {payments && <>
          <h2 id="payments">Payments</h2>
          {can.payments === 'edit' && <p><Link className="btn sm" to={`/admin/payments?student=${s.id}`}>Record payment</Link></p>}
          <div className="table"><table>
            <thead><tr><th>Date</th><th>Amount</th><th>Method</th><th>Months</th><th>Credit used</th><th>Reference</th><th></th></tr></thead>
            <tbody>{!payments.length && <tr><td className="empty" colSpan={7}>No payments.</td></tr>}
              {payments.map(p => <tr key={p.id}><td className="nowrap">{fmt(p.paid_on)}</td><td className="num">{'₹' + p.amount}</td><td>{p.method}</td>
                <td>{p.months_covered}</td><td>{p.credit_used > 0 ? '₹' + p.credit_used : ''}</td><td>{p.reference}</td>
                <td>{!!p.refunded && <span className="st st-failed">Refunded</span>}</td></tr>)}</tbody>
          </table></div>
        </>}
      </div>

      {posts && <div className="pane" id="posts" hidden={pane !== 'posts'}>
        <h2>Posts</h2>
        {can.posts === 'edit' && <p><Link className="btn sm" to={`/admin/posts/new?student=${s.id}`}>New post</Link></p>}
        <div className="table"><table>
          <thead><tr><th>Planned for</th><th>Title</th><th>Status</th></tr></thead>
          <tbody>{!posts.length && <tr><td className="empty" colSpan={3}>No posts.</td></tr>}
            {posts.map(p => <tr key={p.id}><td>{fmt(p.scheduled_at, 'd MMM yyyy, h:mm a')}</td>
              <td><Link to={`/admin/posts/${p.id}`}>{p.title}</Link></td>
              <td><Status s={p.status} /></td></tr>)}</tbody>
        </table></div>
      </div>}

      <div className="pane" id="referrals" hidden={pane !== 'referrals'}>
        <h2>Students they referred</h2>
        <div className="table"><table>
          <thead><tr><th>Student</th><th>Reward</th><th>Due</th><th>Given</th></tr></thead>
          <tbody>{!referrals.length && <tr><td className="empty" colSpan={4}>None yet.</td></tr>}
            {referrals.map(r => <tr key={r.id}><td><Link to={`/admin/students/${r.id}`}>{r.name}</Link></td>
              <td>{r.amount != null ? '₹' + r.amount : 'Not earned yet'}</td><td className="nowrap">{fmt(r.due_on)}</td><td className="nowrap">{fmt(r.given_on)}</td></tr>)}</tbody>
        </table></div>

        <h2 id="ref-opens">Who opened their referral link</h2>
        <div className="table"><table>
          <thead><tr><th>When</th><th>Browser</th><th>Location</th><th>Plans looked at</th><th>Wrote in</th></tr></thead>
          <tbody>{!clicks.length && <tr><td className="empty" colSpan={5}>No opens yet.</td></tr>}
            {clicks.map((c, i) => <tr key={i}><td>{fmt(c.created_at, 'd MMM, h:mm a')}</td>
              <td>{c.browser || '-'}</td><td>{c.location || '-'}</td><td>{c.plans || '-'}</td>
              <td>{c.enquiry_id && <Link to={`/admin/enquiries/${c.enquiry_id}`}>Enquiry</Link>}{' '}
                {c.student_id && <Link to={`/admin/students/${c.student_id}`}>Signed up</Link>}
                {c.enquiry_id == null && c.student_id == null && <span>-</span>}</td></tr>)}</tbody>
        </table></div>

        {visits.length > 0 && <Visits heading="On the site before they joined" visits={visits} />}
      </div>

      <div className="pane" id="onboarding" hidden={pane !== 'onboarding'}>
        <h2>About them</h2>
        <Form key={ver} action={`${base}/onboarding`} className="panel" style={{ maxWidth: 760 }}>
          {!Object.keys(d.answers).length && <p className="muted" style={{ marginTop: 0 }}>They haven't filled the onboarding form yet. You can fill it in for them.</p>}
          <fieldset disabled={!edit}>
            <OnboardingFields answers={d.answers} goals={d.goals} professional={pro} />
            {edit && <p className="actions"><button className="sm">Save</button></p>}
          </fieldset>
        </Form>
      </div>
    </main>
  )
}
