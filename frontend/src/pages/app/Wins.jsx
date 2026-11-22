// app/wins.html (the progress board is also used on the dashboard: <Progress compact />)
import { Fragment, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { fmt, usePage, useSession } from '../../api.jsx'
import { Flash, Head } from '../../components.jsx'

export const path = '/app/wins'

const MEDAL = {
  star: <path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z" />,
  user: <g><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></g>,
  cert: <g><circle cx="12" cy="9" r="5.5" /><path d="M8.5 13.5 7 21l5-2.8 5 2.8-1.5-7.5" /></g>,
  flame: <path d="M12 22c4.2 0 7-2.9 7-6.8 0-4.6-4.2-6.6-4.9-11.2-2.9 1.9-4.6 4.8-4.4 7.9-1.1-.7-1.9-1.9-2.2-3.4C5.4 10.4 5 12.6 5 15.2 5 19.1 7.8 22 12 22z" />,
  up: <g><path d="M3 17l6-6 4 4 8-8" /><path d="M14 7h7v7" /></g>,
  feed: <g><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M7 9h10M7 13h10M7 17h6" /></g>,
  ten: <text x="12" y="16.5" textAnchor="middle" fontSize="12" fontWeight="800" fill="currentColor" stroke="none">10</text>,
}

// A new badge or level since this device last looked: confetti and a card. The first visit on a device only takes note.
function celebrate(b) {
  const key = 'sync-seen-' + b.dataset.who
  const now = { rank: +b.dataset.rank, badges: b.dataset.badges ? b.dataset.badges.split('|') : [] }
  let seen
  try { seen = JSON.parse(localStorage.getItem(key)); localStorage.setItem(key, JSON.stringify(now)) } catch { return }
  if (!seen) return
  const fresh = now.badges.filter(n => seen.badges.indexOf(n) < 0), up = now.rank > seen.rank
  if (!fresh.length && !up) return

  const d = document.createElement('dialog'); d.className = 'celebrate'
  const add = (tag, text, cls) => { const e = document.createElement(tag); e.textContent = text; if (cls) e.className = cls; d.appendChild(e); return e }
  const medal = fresh.length && b.querySelector(`.medal[data-name="${CSS.escape(fresh[0])}"]`)
  if (medal) { const m = medal.parentNode.cloneNode(true); m.className += ' earned pop'; m.querySelectorAll('.lock, b, small, a, .sr').forEach(x => x.remove()); d.appendChild(m) }
  else add('div', '🎉', 'pop big')
  add('p', fresh.length ? (fresh.length > 1 ? 'Badges unlocked' : 'Badge unlocked') : 'Level up', 'k')
  add('h2', fresh.length ? fresh.join(', ') : b.dataset.level)
  add('p', (fresh.length ? b.dataset.earned + ' of ' + b.dataset.of + ' badges.' : '') + (up ? ' You reached ' + b.dataset.level + '.' : '') + ' Keep sharing your wins.', 'muted')
  const ok = add('button', 'Nice!', 'hl'); ok.type = 'button'; ok.onclick = () => d.close()
  d.addEventListener('close', () => d.remove())

  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
    const box = document.createElement('div'), colors = ['#ffe14a', '#16205c', '#0b7a4b', '#2747b8', '#b3203a']
    box.className = 'confetti'; box.setAttribute('aria-hidden', 'true')
    for (let i = 0; i < 90; i++) {
      const c = document.createElement('i')
      c.style.left = Math.random() * 100 + '%'; c.style.background = colors[i % colors.length]
      c.style.animationDelay = Math.random() * 0.7 + 's'
      c.style.setProperty('--x', (Math.random() * 2 - 1) * 140 + 'px'); c.style.setProperty('--r', Math.random() * 900 + 'deg')
      box.appendChild(c)
    }
    d.appendChild(box); setTimeout(() => box.remove(), 4000)
  }
  document.body.appendChild(d); d.showModal()
}

/** progress(stats, compact): level, streak, posts and badges. */
export function Progress({ stats, compact }) {
  const { me } = useSession()
  const ref = useRef(null)
  const earnedNames = stats.badges.filter(b => b.earned).map(b => b.name).join('|')
  useEffect(() => { if (ref.current) celebrate(ref.current) }, [stats.rank, earnedNames])
  return (
    <section ref={ref} className="board" aria-label="Your progress" data-celebrate="" data-who={me?.id} data-rank={stats.rank} data-level={stats.level}
      data-earned={stats.earned} data-of={stats.badges.length} data-badges={earnedNames}>
      <div className="board-cell">
        <span className="k">Level</span>
        <strong className="board-v">{stats.level}</strong>
        <div className="meter" role="progressbar" aria-label="Progress to next level" aria-valuemin="0" aria-valuemax="100" aria-valuenow={stats.pct}><i style={{ width: stats.pct + '%' }} /></div>
        {stats.next != null && <span className="small muted">{stats.toNext + (stats.toNext === 1 ? ' more win to ' : ' more wins to ') + stats.next}</span>}
        {stats.next == null && <span className="small muted">Top level. Keep them coming.</span>}
      </div>
      <div className="board-cell">
        <span className="k">Streak</span>
        <strong className="board-v">{stats.streak >= 2 && <svg className="flame" width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 22c4.2 0 7-2.9 7-6.8 0-4.6-4.2-6.6-4.9-11.2-2.9 1.9-4.6 4.8-4.4 7.9-1.1-.7-1.9-1.9-2.2-3.4C5.4 10.4 5 12.6 5 15.2 5 19.1 7.8 22 12 22z" /></svg>}
          <span>{stats.streak === 1 ? '1 week' : stats.streak + ' weeks'}</span></strong>
        <div className="weeks" aria-hidden="true">{stats.last8.map((w, i) => <i key={i} className={w ? 'on' : ''} />)}</div>
        <span className="small muted">{stats.sharedThisWeek ? 'You shared this week. Nice.' : 'Share something this week to keep it going.'}</span>
      </div>
      <div className="board-cell">
        <span className="k">Posts with Sync</span>
        <strong className="board-v">{stats.posts}</strong>
        <span className="small muted">{stats.posts === 0 ? 'Your first one is on its way.' : (stats.posts === 1 ? 'post' : 'posts') + ' live on your LinkedIn'}</span>
      </div>
      {!compact && <div className="board-cell wide">
        <span className="k">Badges</span>
        <strong className="board-v">{stats.earned + ' of ' + stats.badges.length}</strong>
        <ul className="medals">
          {stats.badges.map(b => (
            <li key={b.name} className={(b.earned ? 'earned ' : '') + 'm-' + b.icon}>
              <span className="medal" data-name={b.name}>
                <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{MEDAL[b.icon]}</svg>
                {!b.earned && <svg className="lock" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></svg>}
              </span>
              <b>{b.name}</b><span className="sr">{b.earned ? '(earned)' : '(not yet)'}</span>
              {!(b.earned || b.link != null) && <small>{b.how}</small>}
              {!b.earned && b.link != null && <a className="small" href={b.link}>{b.how + ' →'}</a>}
            </li>
          ))}
        </ul>
      </div>}
      {compact && <a className="board-cell board-cta" href="/app/wins#share">
        <span className="k">Got news?</span>
        <strong className="board-v">Share a win</strong>
        <span className="small">A course, a project, a score. Your writer takes it from there.</span>
      </a>}
    </section>
  )
}

// Inline checks with the same rules as the server (Wins.problems). The server still checks everything.
const MAX = 6, MB = 1024 * 1024, TYPES = ['image/png', 'image/jpeg', 'image/webp', 'image/heic', 'application/pdf']
const NUM = /^\d{1,6}(\.\d{1,2})?$/
const typeOf = f => (f.type === 'image/heif' || (!f.type && /\.hei[cf]$/i.test(f.name)) ? 'image/heic' : f.type)
const num = v => { v = v.trim().replace(/%$/, '').trim(); return NUM.test(v) ? parseFloat(v) : null }
const canKeep = typeof DataTransfer === 'function'

function rules(F, kept) {
  const kind = F.querySelector('input[name=kind]:checked'), isScore = kind?.value === 'score'
  return {
    kind: () => (kind ? '' : 'Pick what kind of win this is.'),
    title: () => {
      const t = F.elements.title.value.trim()
      return !t ? 'Say what happened in one line.' : t.length < 3 ? 'Add a few more words so your writer knows what happened.'
        : t.length > 150 ? 'Keep it to one line, up to 150 characters.' : ''
    },
    metric: () => (isScore && !F.elements.metric.value.trim() ? 'Say what was scored, e.g. Semester 5 CGPA.' : ''),
    score: () => {
      if (!isScore) return ''
      const v = F.elements.score.value, s = num(v)
      let of = num(F.elements.outOf.value)
      if (!v.trim()) return 'Enter your score.'
      if (s === null) return 'Enter a number, like 75 or 8.2 (up to 2 decimals).'
      if (of === null && !F.elements.outOf.value.trim() && /%\s*$/.test(v)) of = 100
      return of && s > of ? `Your score can't be more than the total (${of}).` : ''
    },
    outOf: () => { const v = F.elements.outOf.value.trim(); return isScore && v && !num(v) ? 'Enter the total as a number above 0, like 100 or 10.' : '' },
    note: () => (F.elements.note.value.trim().length > 3000 ? 'Keep the details under 3000 characters.' : ''),
    files: () => {
      if (kept.length > MAX) return `Attach up to ${MAX} files at a time (you picked ${kept.length}). Remove ${kept.length - MAX}.`
      let total = 0, bad = ''
      kept.forEach(f => {
        total += f.size
        if (!bad && TYPES.indexOf(typeOf(f)) < 0) bad = f.name + " isn't a photo (JPG, PNG, WebP, HEIC) or a PDF."
        if (!bad && f.size > 5 * MB) bad = f.name + ' is over 5 MB.'
      })
      return bad || (total > 40 * MB ? 'These files add up to more than 40 MB. Send fewer at a time.' : '')
    },
  }
}

function Composer({ kinds, metrics, initial }) {
  const { submit } = usePage()
  const formRef = useRef(null), inputRef = useRef(null)
  const [errors, setErrors] = useState({})
  const [touched, setTouched] = useState({})
  const [kept, setKept] = useState([])
  const [count, setCount] = useState((initial.title || '').length)
  const [sending, setSending] = useState(false)

  const check = (names, files = kept) => {
    const R = rules(formRef.current, files), next = {}
    names.forEach(n => { next[n] = R[n]() })
    setErrors(e => ({ ...e, ...next }))
    return next
  }
  const onBlur = n => () => { setTouched(t => ({ ...t, [n]: true })); check([n]) }
  const onInput = n => () => {
    if (touched[n] || errors[n]) check([n])
    if (n === 'title') setCount(formRef.current.elements.title.value.length)
    if (n === 'outOf' && touched.score) check(['score'])
  }
  const onKind = () => check(['kind', ...['metric', 'score', 'outOf'].filter(n => touched[n])])

  // Phones replace the selection on each pick: keep every file, preview it, flag the ones that won't go.
  const syncFiles = files => {
    if (canKeep) { const dt = new DataTransfer(); files.forEach(f => dt.items.add(f)); inputRef.current.files = dt.files }
    setKept(files); check(['files'], files)
  }
  const onPick = () => { const picked = [...inputRef.current.files]; syncFiles(canKeep ? kept.concat(picked) : picked) }
  const previews = kept.map(f => (f.type.indexOf('image/') === 0 && f.type !== 'image/heic' ? URL.createObjectURL(f) : null))
  useEffect(() => () => previews.forEach(u => u && URL.revokeObjectURL(u)), [kept])

  const onSubmit = async e => {
    e.preventDefault()
    const form = e.currentTarget
    const found = check(['kind', 'title', 'metric', 'score', 'outOf', 'note', 'files'])
    setTouched({ kind: true, title: true, metric: true, score: true, outOf: true, note: true, files: true })
    const first = Object.keys(found).find(n => found[n])
    if (first) {
      const el = first === 'kind' ? form.querySelector('input[name=kind]') : first === 'files' ? inputRef.current : form.elements[first]
      el.focus(); el.scrollIntoView({ block: 'center', behavior: 'smooth' })
      return
    }
    setSending(true)
    try {
      const res = await submit('/app/wins', new FormData(form))
      if (res.errors) {
        setErrors(res.errors)
        // Came back from the server with problems: take them to the first one.
        setTimeout(() => { const bad = form.querySelector('[aria-invalid=true]'); (bad?.matches('fieldset') ? bad.querySelector('input') : bad)?.focus() })
      } else if (res.redirect) {
        form.reset(); setKept([]); setErrors({}); setTouched({}); setCount(0)
      }
    } catch {
      alert('That may not have saved: the connection dropped. Check the page, then try again.')
    } finally { setSending(false) }
  }

  const inv = n => (errors[n] ? 'true' : 'false')
  return (
    <section id="share" className="composer">
      <h2>What happened?</h2>
      <form method="post" encType="multipart/form-data" id="win-form" noValidate ref={formRef} onSubmit={onSubmit}>
        <fieldset className="chips" aria-describedby="kind-err" aria-invalid={inv('kind')}>
          <legend>What is it?</legend>
          {kinds.map(([k, v]) => <label key={k}><input type="radio" name="kind" value={k} defaultChecked={initial.kind === k} required onChange={onKind} /><span>{v}</span></label>)}
        </fieldset>
        <p className="field-error" id="kind-err">{errors.kind}</p>

        <label htmlFor="title">In one line</label>
        <input id="title" name="title" required minLength={3} maxLength={150} autoComplete="off" placeholder="Finished the AWS Cloud Practitioner course"
          defaultValue={initial.title} aria-describedby="title-err title-count" aria-invalid={inv('title')} onBlur={onBlur('title')} onInput={onInput('title')} />
        <p className="field-meta"><span className="field-error" id="title-err">{errors.title}</span><span className="count" id="title-count" aria-live="off">{count + ' / 150'}</span></p>

        {/* Shown only for "Score or result" (pure CSS, see .composer:has). */}
        <div className="score-fields">
          <div className="grow"><label htmlFor="metric">What was scored?</label>
            <input id="metric" name="metric" maxLength={80} list="metric-list" placeholder="Semester 5 CGPA" defaultValue={initial.metric}
              aria-describedby="metric-err metric-hint" aria-invalid={inv('metric')} onBlur={onBlur('metric')} onInput={onInput('metric')} />
            <datalist id="metric-list">{metrics.map(m => <option key={m} value={m} />)}</datalist>
            <p className="field-error" id="metric-err">{errors.metric}</p>
            {metrics.length > 0 && <p className="hint" id="metric-hint">Use the same name as last time and we'll show your progress.</p>}</div>
          <div><label htmlFor="score">Your score</label>
            <input id="score" name="score" inputMode="decimal" maxLength={12} placeholder="75" defaultValue={initial.score}
              aria-describedby="score-err" aria-invalid={inv('score')} onBlur={onBlur('score')} onInput={onInput('score')} />
            <p className="field-error" id="score-err">{errors.score}</p></div>
          <div><label htmlFor="outOf">Out of <span className="opt">(optional)</span></label>
            <input id="outOf" name="outOf" inputMode="decimal" maxLength={10} placeholder="100" defaultValue={initial.outOf}
              aria-describedby="outOf-err" aria-invalid={inv('outOf')} onBlur={onBlur('outOf')} onInput={onInput('outOf')} />
            <p className="field-error" id="outOf-err">{errors.outOf}</p></div>
        </div>

        <label htmlFor="note">Anything we should know? <span className="opt">(optional)</span></label>
        <textarea id="note" name="note" maxLength={3000} placeholder="Who you worked with, what was hard, what you learned. Rough notes are fine."
          defaultValue={initial.note} aria-describedby="note-err" aria-invalid={inv('note')} onBlur={onBlur('note')} onInput={onInput('note')} />
        <p className="field-error" id="note-err">{errors.note}</p>

        <label htmlFor="files">Photos and certificates <span className="opt">(optional)</span></label>
        <div className="drop">
          <input id="files" name="files" type="file" multiple accept="image/*,.heic,.heif,application/pdf" aria-describedby="files-err files-hint"
            aria-invalid={inv('files')} ref={inputRef} onChange={onPick} />
          <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 16V4M7 9l5-5 5 5" /><path d="M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3" /></svg>
          <span><b>Add photos or PDFs</b><br /><span className="small muted" id="files-hint">Up to 6, 5 MB each. Tap again to add more.</span></span>
        </div>
        <p className="field-error" id="files-err">{errors.files}</p>
        <ul className="picked" id="picked" aria-live="polite">
          {kept.map((f, i) => (
            <li key={i + f.name} className={TYPES.indexOf(typeOf(f)) < 0 || f.size > 10 * MB || i >= MAX ? 'bad' : undefined}>
              {previews[i] && <img alt="" src={previews[i]} />}
              <span>{f.name + ' (' + (f.size / MB).toFixed(1) + ' MB)'}</span>
              {canKeep && <button type="button" className="ghost sm" aria-label={'Remove ' + f.name} onClick={() => syncFiles(kept.filter((_, j) => j !== i))}>Remove</button>}
            </li>
          ))}
        </ul>

        <p className="actions"><button className="hl" id="win-send" disabled={sending}>{sending ? 'Sending…' : 'Send to my writer'}</button>
          <span className="small muted"> You don't write anything. We do.</span></p>
      </form>
    </section>
  )
}

const isImage = f => f.content_type !== 'application/pdf' && f.content_type !== 'image/heic'

export default function Wins({ data }) {
  const { wins, stats, kinds, metrics, form } = data
  return (
    <main id="main" className="wrap">
      <Head title="My wins | Sync" desc="Tell your writer what you did" />
      <h1>My wins</h1>
      <p className="lead small-lead">Passed an exam, finished a project, got a certificate? Tell your writer here. We turn it into a post in your voice and pick the right day for it.</p>
      <Flash />
      <Progress stats={stats} />
      <Composer kinds={kinds} metrics={metrics} initial={form} />

      {stats.scores.length > 0 && <section>
        <h2>Your scores</h2>
        <div className="scores">
          {stats.scores.map(g => {
            const { delta: d, up, unit } = g.latest
            return (
              <div className="panel score-card" key={g.metric}>
                <b>{g.metric}</b>
                <div className="trail">{g.entries.map((e, i) => <Fragment key={i}>{i > 0 && <span aria-hidden="true">›</span>}<strong className="num" title={fmt(e.created_at, 'd MMM yyyy')}>{e.display}</strong></Fragment>)}</div>
                {d != null && <span className={'delta ' + (up > 0 ? 'up' : up < 0 ? 'down' : '')}>
                  {up > 0 ? 'Up ' + d + unit + ' since last time' : up < 0 ? 'Down ' + d + unit + '. Next one, then.' : 'Same as last time'}</span>}
              </div>
            )
          })}
        </div>
      </section>}

      <h2>Sent so far</h2>
      {!wins.length && <p className="panel muted">Nothing yet. Your first win starts your streak.</p>}
      <ul className="wins">
        {wins.map(w => (
          <li className="win" key={w.id}>
            <div className="win-head">
              <span className="tag soft">{w.kind_label}</span>
              <span className={'st st-win-' + w.status}>{w.status_label}</span>
            </div>
            <b className="win-title">{w.title}</b>
            <span className="when">{fmt(w.created_at, 'd MMM yyyy')}</span>
            {w.display != null && <p className="win-score"><span>{w.metric}</span>: <strong className="num">{w.display}</strong></p>}
            {w.note && <p className="win-note">{w.note}</p>}
            {w.files.length > 0 && <div className="thumbs">
              {w.files.map(f => (
                <a key={f.id} href={`/api/app/wins/files/${f.id}`} target="_blank" rel="noopener">
                  {isImage(f) ? <img src={`/api/app/wins/files/${f.id}`} alt={f.name} loading="lazy" width="88" height="88" />
                    : <span className="filechip">{f.name}</span>}
                </a>
              ))}
            </div>}
            {w.post_id && <Link className="small" to={`/app/posts/${w.post_id}`}>{'See the post: ' + w.post_title}</Link>}
          </li>
        ))}
      </ul>
    </main>
  )
}
