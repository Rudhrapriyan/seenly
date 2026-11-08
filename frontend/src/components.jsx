// The Thymeleaf fragments (fragments.html) as components. Same markup and class names, so site.css styles them as before.
import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { cap, fmt, money, post, usePage, useSession } from './api.jsx'
import { SyncPush } from './push.js'

/** head(title, desc, path, index): sets the tab title and meta tags. */
export function Head({ title, desc, index = false, jsonLd }) {
  const { baseUrl } = useSession()
  const loc = useLocation()
  useEffect(() => {
    document.title = title || 'Sync'
    const meta = (attr, name, content) => {
      let el = document.head.querySelector(`meta[${attr}="${name}"]`)
      if (content == null) return el?.remove()
      if (!el) { el = document.createElement('meta'); el.setAttribute(attr, name); document.head.appendChild(el) }
      el.setAttribute('content', content)
    }
    meta('name', 'description', desc)
    meta('name', 'robots', index ? null : 'noindex, nofollow')
    const url = index && baseUrl ? baseUrl + loc.pathname : null
    for (const [k, v] of [['og:title', title], ['og:description', desc], ['og:url', url], ['og:type', 'website'], ['og:site_name', 'Sync'],
      ['og:locale', 'en_IN'], ['og:image', baseUrl && index ? baseUrl + '/img/og.png?v=2' : null]]) meta('property', k, index ? v : null)
    for (const [k, v] of [['twitter:card', 'summary_large_image'], ['twitter:title', title], ['twitter:description', desc]]) meta('name', k, index ? v : null)
    let canon = document.head.querySelector('link[rel=canonical]')
    if (url) { if (!canon) { canon = document.createElement('link'); canon.rel = 'canonical'; document.head.appendChild(canon) } canon.href = url } else canon?.remove()
    let ld = document.getElementById('jsonld')
    if (jsonLd) { if (!ld) { ld = document.createElement('script'); ld.type = 'application/ld+json'; ld.id = 'jsonld'; document.head.appendChild(ld) } ld.textContent = jsonLd } else ld?.remove()
  }, [title, desc, index, url_key(loc.pathname, baseUrl), jsonLd])
  return null
}
const url_key = (p, b) => p + (b || '')

export const LogoMark = () => (
  <svg className="mark" width="30" height="30" viewBox="0 0 64 64" aria-hidden="true">
    <rect width="64" height="64" rx="16" fill="#16205c" />
    <path d="M14 52H33a8 8 0 0 0 0-16H30a8 8 0 0 1 0-16H37L47 12M38 11L47 12L46 21" fill="none" stroke="#ffe14a" strokeWidth="7" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)

const Icon = ({ d, size = 20 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={d} /></svg>
)

/** Eye button on a password field: show/hide what was typed. Use instead of <input type="password">. */
export function Password(props) {
  const [show, setShow] = useState(false)
  return (
    <span className="pw">
      <input {...props} type={show ? 'text' : 'password'} />
      <button type="button" className="eye" aria-label={show ? 'Hide password' : 'Show password'} aria-pressed={show} onClick={() => setShow(!show)}>
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3" /><path className="slash" d="M3 3l18 18" /></svg>
      </button>
    </span>
  )
}

/** site-header: offer bar + public nav. offer comes from the page data. */
export function SiteHeader({ offer }) {
  const { me } = useSession()
  const { pathname: path } = useLocation()
  const cur = p => (path === p ? 'page' : undefined)
  return (<>
    <a className="skip" href="#main">Skip to content</a>
    {offer && <div className="offerbar">
      {offer.seats_left != null
        ? <span>{`${offer.offer_label}: ₹${offer.now_price} instead of ₹${offer.was_price}. ${offer.seats_left} of ${offer.seats_total} seats left.`}</span>
        : <span>{`${offer.offer_label} on ${offer.name}: save ₹${offer.save}${offer.days_left != null ? ', ends in ' + offer.days_left + ' days' : ''}.`}</span>}
      {' '}<Link to="/pricing">See plans</Link>
    </div>}
    <header className="site-top">
      <div className="wrap">
        <Link className="logo" to="/" aria-label="Sync home"><LogoMark />sync</Link>
        <nav aria-label="Main">
          <Link className="hide-sm" to="/how-it-works" aria-current={cur('/how-it-works')}>How it works</Link>
          <Link className="hide-sm" to="/pricing" aria-current={cur('/pricing')}>Pricing</Link>
          <Link className="hide-sm" to="/faq" aria-current={cur('/faq')}>FAQ</Link>
          {!me && <Link to="/login">Log in</Link>}
          {!me && <Link className="hide-sm" to="/signup">Sign up</Link>}
          {me && <Link to={me.role === 'student' ? '/app' : '/admin'}>My account</Link>}
          <Link className="btn hl sm" to="/enquire">Talk to us</Link>
        </nav>
      </div>
    </header>
  </>)
}

export function SiteFooter({ offer, ready }) {
  const { pathname: path } = useLocation()
  useEffect(() => { // site.js: scroll motion for the public pages, run once the page's content has rendered
    if (!ready) return
    // ponytail: each run adds its own scroll listeners; fine for a few page views, make site.js a module if it ever matters
    const s = document.createElement('script'); s.src = '/site.js'; document.body.appendChild(s)
    return () => s.remove()
  }, [path, ready])
  return (<>
    <footer className="site-foot">
      <div className="wrap">
        <div><strong>Sync</strong><br />Sync your profile. Get found.<br />LinkedIn posts for students and working professionals in India.</div>
        <nav aria-label="Footer">
          <Link to="/how-it-works">How it works</Link><Link to="/pricing">Pricing</Link><Link to="/faq">FAQ</Link>
          <Link to="/privacy">Privacy</Link><Link to="/terms">Terms</Link><Link to="/login">Log in</Link>
        </nav>
      </div>
    </footer>
    {path !== '/enquire' && <div className="stickycta">
      <span>{offer && offer.seats_left != null ? `${offer.seats_left} founding seats left at ₹${offer.now_price}` : 'Plans from ₹199 a month'}</span>
      <Link className="btn hl sm" to="/enquire">Talk to us</Link>
    </div>}
  </>)
}

const tabActive = (t, uri) => (t.href === '/app' || t.href === '/admin' ? uri === t.href : uri.startsWith(t.href) || (t.also && uri.startsWith(t.also)))

function SideLink({ t, chatDot }) {
  const { pathname } = useLocation()
  return (
    <Link to={t.href} aria-current={tabActive(t, pathname) ? 'page' : undefined}>
      <Icon d={t.icon} /><span>{t.label}</span>
      {t.key === 'messages' && chatDot && <span className="newdot"><span className="sr">, new messages</span></span>}
    </Link>
  )
}

function PushBar({ vapidKey }) {
  const { pathname } = useLocation()
  const nav = useNavigate()
  const [mode, setMode] = useState(null)
  useEffect(() => {
    if (!vapidKey) return
    SyncPush.setKey(vapidKey)
    const m = SyncPush.barMode(pathname)
    if (m === 'setup') nav('/notifications/setup?installed')
    else setMode(m)
  }, [vapidKey])
  if (!mode) return null
  return (
    <div className="pushbar" id="pushbar">
      <span id="push-text">{mode === 'ios-install' ? 'On iPhone, add Sync to your Home Screen to get notifications.' : "Get a notification on this device when there's something new for you."}</span>
      {mode === 'ask' && <button type="button" className="hl sm" onClick={() => SyncPush.turnOn().then(() => setMode(null))}>Turn on</button>}
      {mode === 'ios-install' && <Link className="btn sm" to="/notifications/setup">Show me how</Link>}
      <button type="button" className="ghost sm" onClick={() => { setMode(null); SyncPush.store('push-later', '1') }}>Not now</button>
    </div>
  )
}

/** app-header: client sidebar + phone tab bar, or the team sidebar with "More"; bell, logout, push bar. */
export function AppHeader() {
  const s = useSession()
  const { me } = s
  const { pathname } = useLocation()
  const nav = useNavigate()
  const [open, setOpen] = useState(false)
  useEffect(() => setOpen(false), [pathname])
  if (!me) return null
  const student = me.role === 'student'
  const logout = async e => {
    e.preventDefault()
    await SyncPush.beforeLogout()
    await post('/logout')
    await s.reload()
    nav('/')
  }
  const moreOpen = (s.more || []).some(t => tabActive(t, pathname))
  return (
    <header className="app-top" data-open={open ? '' : undefined}>
      <a className="skip" href="#main">Skip to content</a>
      <div className="wrap">
        <Link className="logo" to={student ? '/app' : '/admin'} aria-label="Sync home"><LogoMark /><span className="hide-sm">sync</span></Link>
        {student && <>
          <nav aria-label="Main" className="side student-nav">{s.clientTabs?.map(t => <SideLink key={t.key} t={t} />)}</nav>
          <nav aria-label="Main" className="tabbar">
            {s.clientTabs?.map(t => <Link key={t.key} to={t.href} aria-current={tabActive(t, pathname) ? 'page' : undefined}><Icon d={t.icon} size={24} /><span>{t.shortLabel}</span></Link>)}
          </nav>
        </>}
        {!student && <>
          <button type="button" className="menu-btn" aria-controls="side" aria-expanded={open} onClick={() => setOpen(!open)}>
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16" /></svg>Menu</button>
          <nav aria-label="Main" className="side" id="side">
            {s.menu?.map(g => <div key={g.group} className="side-group"><p className="side-h">{g.group}</p>{g.tabs.map(t => <SideLink key={t.key} t={t} chatDot={s.chatDot} />)}</div>)}
            {s.more?.length > 0 && <details className="side-more" open={moreOpen || undefined}>
              <summary>More <span className="side-n">{s.more.length}</span></summary>
              {s.more.map(t => <SideLink key={t.key} t={t} chatDot={s.chatDot} />)}
            </details>}
          </nav>
        </>}
        <div className="me">
          <span className="me-name">{me.name}</span>
          <Link className="bell" to="/notifications" aria-label={s.unread > 0 ? `${s.unread} unread updates` : 'Updates'}>
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" /><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" /></svg>
            {s.unread > 0 && <b>{s.unread}</b>}</Link>
          <form method="post" id="logout" onSubmit={logout}><button type="submit">Log out</button></form>
        </div>
      </div>
      <PushBar vapidKey={s.vapidKey} />
    </header>
  )
}

/** flash: the ok / error message the last form left. Reads the page's flash unless given one. */
export function Flash({ ok, error }) {
  const page = usePage()
  const f = page?.flash || {}
  ok = ok ?? f.ok
  error = error ?? f.error
  return (<>
    {ok && <p className="flash ok" role="status">{ok}</p>}
    {error && <p className="flash error" role="alert">{error}</p>}
  </>)
}

/** Status badge. Students never see provider errors: failed reads as "Delayed". */
export const Status = ({ s, student = false }) => (
  <span className={'st st-' + s}>
    {student && s === 'failed' ? 'Delayed' : student && s === 'pending_approval' ? 'Needs your reply' : student && s === 'changes_requested' ? "We're editing" : cap((s || '').replaceAll('_', ' '))}
  </span>
)

const addMonths = (ym, n) => { const [y, m] = ym.split('-').map(Number); const d = new Date(Date.UTC(y, m - 1 + n, 1)); return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}` }

/** calendar(weeks, month, base, link, showStudent). month: "2026-11"; weeks: [[{date, inMonth, today, posts:[...]}]]. */
export function Calendar({ weeks, month, base, link, showStudent, pending }) {
  const sep = base.includes('?') ? '&' : '?'
  return (<>
    <div className="calnav">
      <Link className="btn ghost sm" to={`${base}${sep}m=${addMonths(month, -1)}`} aria-label="Previous month">‹ Prev</Link>
      <h2>{fmt(month + '-01', 'MMMM yyyy')}</h2>
      <Link className="btn ghost sm" to={`${base}${sep}m=${addMonths(month, 1)}`} aria-label="Next month">Next ›</Link>
    </div>
    {pending && <p className="muted">{pending.total === 0 ? 'No posts this month.'
      : `${pending.pending} of ${pending.total}${pending.total === 1 ? ' post' : ' posts'} this month still to go out${pending.approval > 0 ? ', ' + pending.approval + ' waiting for approval' : ''}.`}</p>}
    <div className="cal">
      {['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map(d => <div className="dow" key={d}>{d}</div>)}
      {weeks.flat().map(d => (
        <div key={d.date} className={'day' + (d.inMonth ? '' : ' out') + (d.today ? ' today' : '') + (d.posts.length ? '' : ' empty')}>
          <span className="dnum" aria-label={fmt(d.date, 'EEEE d MMMM')}>{fmt(d.date, 'd')}</span>
          {d.posts.map(p => <Link key={p.id} to={link + p.id} className={'st-' + p.status} title={p.title}>
            {fmt(p.scheduled_at, 'h:mm a') + ' ' + (showStudent ? p.student_name + ': ' : '') + p.title}</Link>)}
        </div>
      ))}
    </div>
  </>)
}

/** onboarding-fields(answers, goals, professional): the onboarding answers in the client's words. goals: [[key, label]]. */
export function OnboardingFields({ answers = {}, goals = [], professional }) {
  const a = k => answers[k] ?? ''
  return (<>
    <label htmlFor="projects">Projects</label>
    <textarea id="projects" name="projects" maxLength={3000} placeholder="What you built, the problem, the stack, what was hard, links" defaultValue={a('projects')} />
    <label htmlFor="internships">{professional ? 'Work: roles, launches, results' : 'Internships and work'}</label>
    <textarea id="internships" name="internships" maxLength={3000} placeholder="Where, what you did, what you learned" defaultValue={a('internships')} />
    <label htmlFor="achievements">Wins</label>
    <textarea id="achievements" name="achievements" maxLength={3000} placeholder="Hackathons, certifications, promotions, papers, talks, awards" defaultValue={a('achievements')} />
    <label htmlFor="skills">Skills</label>
    <textarea id="skills" name="skills" maxLength={3000} style={{ minHeight: 70 }} defaultValue={a('skills')} />
    <label htmlFor="headline">How you want to be known (one line)</label>
    <input id="headline" name="headline" maxLength={220} defaultValue={a('headline')} placeholder="e.g. Backend developer who makes slow systems fast" />
    <label htmlFor="goal_type">What do you want LinkedIn to do for you?</label>
    <select id="goal_type" name="goal_type" defaultValue={a('goal_type')}>
      <option value="">Choose one</option>
      {goals.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
    </select>
    <div className="goal-other">
      <label htmlFor="goal_other">Your goal</label>
      <input id="goal_other" name="goal_other" maxLength={200} defaultValue={a('goal_other')} placeholder="e.g. Get into a master's program abroad" />
    </div>
    <p className="hint">If you run out of things to share, we'll post content related to your goal, like your take on a trend, what you're learning, or lessons from past work. You still check every post.</p>
    <label htmlFor="goals">Anything specific about that goal?</label>
    <textarea id="goals" name="goals" maxLength={3000} style={{ minHeight: 70 }} placeholder="The roles, companies or clients you want to be noticed by" defaultValue={a('goals')} />
    <label htmlFor="tone">Tone</label>
    <select id="tone" name="tone" defaultValue={a('tone') || 'formal'}>
      <option value="formal">Formal and professional</option>
      <option value="casual">Casual, like talking to a friend</option>
    </select>
    <label htmlFor="avoid">Topics to avoid</label>
    <textarea id="avoid" name="avoid" maxLength={3000} style={{ minHeight: 70 }} defaultValue={a('avoid')} />
    <label htmlFor="conditions">Conditions while posting</label>
    <textarea id="conditions" name="conditions" maxLength={3000} style={{ minHeight: 70 }} defaultValue={a('conditions')} placeholder="e.g. Don't name my employer, no posts on weekends, always tag my college" />
  </>)
}

/** visits(heading): what a lead did on the site before writing. */
export const Visits = ({ heading, visits }) => (
  <section className="panel" id="visits" style={{ marginTop: 16 }}>
    <h2 style={{ marginTop: 0 }}>{heading}</h2>
    {!visits.length && <p className="muted">Nothing recorded (no referral link, or they didn't stay on a plan for 5 seconds).</p>}
    <ul className="tl">{visits.map((v, i) => <li key={i}>
      <div><span className="who">{v.kind === 'ref_click' ? 'Opened the referral link from ' + (v.referrer || 'a client') : `Looked at ${v.plan} for ${v.secs}s${v.tapped ? ', tapped it' : ''}`}</span>
        <span className="when">{fmt(v.created_at, 'd MMM yyyy, h:mm a')}</span></div>
      <div className="tlb small muted">{(v.browser || 'Unknown browser') + (v.location ? ' · ' + v.location : '') + (v.page ? ' · ' + v.page : '')}</div></li>)}</ul>
  </section>
)

/** ledger: the plans list on Home and Pricing. */
export const Ledger = ({ plans, addon }) => (
  <div className="ledger" data-stagger="">
    {plans.map(p => (
      <div key={p.name} className={'lrow' + (p.featured ? ' feat' : '')} data-plan={p.name}>
        <div>
          <div className="pname">{p.name}</div>
          {p.offer_live && p.offer_label && <span className="tag">{p.offer_label}</span>}
          {p.featured && !p.offer_live && <span className="tag soft">Most picked</span>}
        </div>
        <div className="price num">
          {p.was_price != null && <span className="was">₹{money(p.was_price)}</span>}
          <span>₹{money(p.now_price)}</span>
          <small>{p.months === 1 ? '/month' : `for ${p.months} months`}</small>
        </div>
        <div className="pposts"><strong>{p.posts_per_month}</strong> posts a month
          {p.seats_left != null && <div className="small muted">{`${p.seats_left} of ${p.seats_total} seats left`}</div>}
          {p.days_left != null && <div className="small muted">{`Offer ends in ${p.days_left}${p.days_left === 1 ? ' day' : ' days'}`}</div>}
        </div>
        <div className="pblurb">{p.blurb}</div>
      </div>
    ))}
    <div className="lrow addon">
      <div><div className="pname">+{addon.posts} posts</div><span className="tag soft">Add-on</span></div>
      <div className="price num"><span>₹{addon.price}</span><small>/month</small></div>
      <div className="pposts">On top of any plan</div>
      <div className="pblurb">Want more than 10 a month? Add 5 more. 15 is the most we post for anyone, so your feed never looks like spam.</div>
    </div>
  </div>
)
