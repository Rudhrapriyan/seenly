// error.html: /error?status=404|403|429|500. (main.jsx shows its own not-found / error states for API failures.)
import { useSearchParams } from 'react-router-dom'
import { Head } from '../../components.jsx'

export const path = '/error'
export const layout = 'header' // like the Java page: no site footer

export default function ErrorPage() {
  const [q] = useSearchParams()
  const status = Number(q.get('status')) || 500
  return (
    <main id="main" className="wrap">
      <Head title="Something went wrong | Sync" />
      <h1>{status === 404 ? 'Page not found' : status === 403 ? 'No access' : status === 429 ? 'Slow down' : 'Something went wrong'}</h1>
      <p>{status === 404 ? "That page doesn't exist, or it isn't yours to see." : status === 403 ? "You don't have access to this section. Ask the admin if you need it." : status === 429 ? 'Too many attempts. Please try again in a while.' : 'Please try again. If it keeps happening, tell us.'}</p>
      <p><a className="btn" href="/">Go home</a></p>
    </main>
  )
}
