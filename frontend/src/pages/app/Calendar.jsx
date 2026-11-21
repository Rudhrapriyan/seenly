// app/calendar.html
import { Calendar as Cal, Head } from '../../components.jsx'

export const path = '/app/calendar'

export default function Calendar({ data }) {
  return (
    <main id="main" className="wrap">
      <Head title="Calendar | Sync" desc="Your post calendar" />
      <h1>Your posts</h1>
      <Cal weeks={data.weeks} month={data.month} base="/app/calendar" link="/app/posts/" showStudent={false} pending={data.pending} />
      <p className="legend">
        <span className="st st-pending_approval">Needs your reply</span>
        <span className="st st-changes_requested">We're editing</span>
        <span className="st st-scheduled">Scheduled</span>
        <span className="st st-published">Published</span>
      </p>
    </main>
  )
}
