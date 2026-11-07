// Talking to the FastAPI backend, and the page plumbing every page uses.
//
// A page is src/pages/**/<Name>.jsx exporting `path` (React Router pattern, same URL as the Java app) and a default
// component. Its data comes from GET /api + the page URL (the Thymeleaf model); usePage() returns it.
// Forms: <Form action="/admin/students/5"> posts its fields in the background to /api/admin/students/5 (like forms.js).
// The server answers {redirect, ok?, error?, ...flash}: same page → data reloads in place with the flash; other page →
// navigate there with the flash. {error} alone keeps the form as typed and shows the message.
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

export const HEADERS = { 'X-Requested-With': 'sync' }

export async function getJson(url) {
  const r = await fetch(url, { credentials: 'same-origin', cache: 'no-store' })
  const j = r.headers.get('content-type')?.includes('json') ? await r.json() : {}
  return { status: r.status, body: j }
}

/** POST fields to /api + path. data: FormData | object. Sends urlencoded (so the activity log sees the fields) unless a file is in it. */
export async function post(path, data = {}) {
  const fd = data instanceof FormData ? data : Object.entries(data).reduce((f, [k, v]) => (v != null && f.append(k, v), f), new FormData())
  const hasFile = [...fd.values()].some(v => v instanceof File && v.size > 0)
  const body = hasFile ? fd : new URLSearchParams([...fd.entries()].filter(([, v]) => !(v instanceof File)))
  const r = await fetch('/api' + path, { method: 'POST', body, headers: HEADERS, credentials: 'same-origin' })
  const j = r.headers.get('content-type')?.includes('json') ? await r.json() : {}
  if (r.status === 413) return { error: "That didn't send: a file is over 5 MB, or the files add up to more than 40 MB. Remove the big ones and try again." }
  if (!r.ok && !j.error && !j.redirect) return { error: 'Something went wrong. Please try again.' }
  return j
}

export const SessionCtx = createContext({ me: null })
export const useSession = () => useContext(SessionCtx)

export const PageCtx = createContext(null)
/** { data, reload, flash, setFlash, submit } for the current page. */
export const usePage = () => useContext(PageCtx)

/** Loads the page's data and owns its flash message. Used by the router for every page. */
export function usePageData(reloadSession) {
  const loc = useLocation(), nav = useNavigate()
  const [data, setData] = useState(null)
  const [flash, setFlash] = useState(loc.state?.flash || null)
  const key = loc.pathname + loc.search

  const load = useCallback(async () => {
    const { status, body } = await getJson('/api' + key)
    if (status === 401) return nav(body.redirect || '/login', { replace: true })
    if (status >= 400 && status !== 404) return setData({ __error: body.error || 'Something went wrong.', __status: status })
    setData(body)
  }, [key])

  useEffect(() => { setData(null); setFlash(loc.state?.flash || null); load() }, [key])

  const submit = useCallback(async (action, fd) => {
    const res = await post(action, fd)
    const { redirect, ...rest } = res
    if (!redirect) { setFlash({ error: res.error }); window.scrollTo?.(0, 0); return res }
    const [path, query = ''] = redirect.split('?')
    reloadSession?.()
    if (path === loc.pathname && (query ? '?' + query : '') === loc.search) {
      setFlash(Object.keys(rest).length ? rest : null)
      await load()
    } else if (redirect.startsWith('/api/') || /^https?:/.test(redirect)) {
      window.location.assign(redirect)
    } else {
      nav(redirect, { state: { flash: Object.keys(rest).length ? rest : null } })
    }
    return res
  }, [loc.pathname, loc.search, load])

  return { data, reload: load, flash, setFlash, submit }
}

/** forms.js as a component. Pass action (the Java form action) or put formAction on a submit button.
 *  confirm="..." asks first. Without action it posts to the current page path. */
export function Form({ action, confirm: ask, children, onDone, ...rest }) {
  const { submit } = usePage()
  const loc = useLocation()
  const onSubmit = async e => {
    e.preventDefault()
    const s = e.nativeEvent.submitter
    if (ask && !window.confirm(ask)) return
    if (s?.dataset.confirm && !window.confirm(s.dataset.confirm)) return
    const fd = new FormData(e.currentTarget)
    if (s?.name) fd.append(s.name, s.value)
    const to = s?.getAttribute('formaction') || action || loc.pathname
    const form = e.currentTarget, buttons = [...form.querySelectorAll('button')]
    buttons.forEach(b => (b.disabled = true))
    try {
      const res = await submit(to, fd)
      onDone?.(res, form)
    } catch {
      alert('That may not have saved: the connection dropped. Check the page, then try again.')
    } finally { buttons.forEach(b => (b.disabled = false)) }
  }
  return <form method="post" onSubmit={onSubmit} {...rest}>{children}</form>
}

/** Re-fetches the page data every ms while the tab is visible (the chat poll). */
export function usePoll(ms = 3000) {
  const { reload } = usePage()
  const ref = useRef(reload); ref.current = reload
  useEffect(() => {
    const tick = () => { if (!document.hidden) ref.current() }
    const id = setInterval(tick, ms)
    document.addEventListener('visibilitychange', tick)
    return () => { clearInterval(id); document.removeEventListener('visibilitychange', tick) }
  }, [ms])
}

// ---------- dates: the server sends IST wall-clock strings ("2026-11-28T09:05:00", "2026-11-28"); format their parts
// directly, so the browser's own time zone never shifts them (the Java app formatted server-side in IST). ----------
const MON = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
const DAY = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']

export function parts(s) {
  if (!s) return null
  const m = String(s).match(/^(\d{4})-(\d{2})(?:-(\d{2}))?(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?/)
  if (!m) return null
  const [y, mo, d = 1, h = 0, mi = 0, sec = 0] = m.slice(1).map(x => (x == null ? undefined : +x))
  return { y, mo, d, h, mi, sec, dow: new Date(Date.UTC(y, mo - 1, d)).getUTCDay() }
}

/** Java DateTimeFormatter patterns as the templates used them: d dd M MM MMM MMMM yy yyyy EEE EEEE h hh H HH mm a. */
export function fmt(s, pattern = 'd MMM yyyy') {
  const p = parts(s)
  if (!p) return ''
  const h12 = p.h % 12 || 12, pad = n => String(n).padStart(2, '0')
  const T = {
    yyyy: p.y, yy: pad(p.y % 100), MMMM: MON[p.mo - 1], MMM: MON[p.mo - 1].slice(0, 3), MM: pad(p.mo), M: p.mo,
    dd: pad(p.d), d: p.d, EEEE: DAY[p.dow], EEE: DAY[p.dow].slice(0, 3), HH: pad(p.h), H: p.h, hh: pad(h12), h: h12,
    mm: pad(p.mi), ss: pad(p.sec), a: p.h < 12 ? 'AM' : 'PM',
  }
  return pattern.replace(/'([^']*)'|yyyy|yy|MMMM|MMM|MM|M|dd|d|EEEE|EEE|HH|H|hh|h|mm|ss|a/g, (t, lit) => (lit != null ? lit : T[t]))
}

/** ₹ amounts like #numbers.formatInteger(x, 1, 'COMMA'). */
export const money = n => (n == null ? '' : Number(n).toLocaleString('en-IN', { maximumFractionDigits: 0 }))

export const cap = s => (s ? s[0].toUpperCase() + s.slice(1) : '')

/** "4 Nov at 10:30 AM"-style relative bits are page-specific; this is the common date-time one. */
export const when = s => fmt(s, 'd MMM yyyy, h:mm a')
