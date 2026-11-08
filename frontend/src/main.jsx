// Routes come from the page files themselves: every src/pages/**/*.jsx exports `path` (or `paths`) and,
// optionally, `layout`: 'site' (public header/footer, default for non-/app, non-/admin pages), 'header' (public header only), 'app' (app header; default
// for /app, /admin, /notifications) or 'none' (the page draws everything).
import { StrictMode, useCallback, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom'
import { PageCtx, SessionCtx, getJson, usePageData } from './api.jsx'
import { AppHeader, SiteFooter, SiteHeader } from './components.jsx'
import './site.css'

const pages = Object.values(import.meta.glob('./pages/**/*.jsx', { eager: true }))
  .flatMap(m => (m.paths || [m.path]).filter(Boolean).map(path => ({ path, Page: m.default, layout: m.layout })))

const defaultLayout = path => (/^\/(app|admin|notifications)/.test(path) ? 'app' : 'site')

function Shell({ Page, layout, reloadSession }) {
  const page = usePageData(reloadSession)
  const { data } = page
  useEffect(() => {
    document.body.className = layout === 'app' ? 'app' : ''
  }, [layout])
  const body = data == null ? <main id="main" className="wrap page" aria-busy="true" />
    : data.__error ? <main id="main" className="wrap page"><h1>{data.__status === 403 ? 'No access' : 'Something went wrong'}</h1><p>{data.__error}</p></main>
      : <Page data={data} />
  return (
    <PageCtx.Provider value={page}>
      {layout === 'app' && <AppHeader />}
      {(layout === 'site' || layout === 'header') && <SiteHeader offer={data?.offer} />}
      {body}
      {layout === 'site' && <SiteFooter offer={data?.offer} ready={data != null && !data.__error} />}
    </PageCtx.Provider>
  )
}

function NotFound() {
  return <main id="main" className="wrap page"><h1>Page not found</h1><p><a href="/">Go to the home page</a></p></main>
}

function App() {
  const [session, setSession] = useState(null)
  const loc = useLocation()
  const reload = useCallback(() => getJson('/api/session').then(r => setSession({ ...r.body, reload })), [])
  useEffect(() => { reload() }, [loc.pathname])
  useEffect(() => { window.scrollTo(0, 0) }, [loc.pathname])
  if (!session) return null
  return (
    <SessionCtx.Provider value={session}>
      <Routes>
        {pages.map(({ path, Page, layout }) => (
          <Route key={path} path={path} element={<Shell key={path} Page={Page} layout={layout || defaultLayout(path)} reloadSession={reload} />} />
        ))}
        <Route path="*" element={<><SiteHeader /><NotFound /></>} />
      </Routes>
    </SessionCtx.Provider>
  )
}

createRoot(document.getElementById('root')).render(<StrictMode><BrowserRouter><App /></BrowserRouter></StrictMode>)
