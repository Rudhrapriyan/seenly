// public/how.html
import { Link } from 'react-router-dom'
import { Head } from '../../components.jsx'

export const path = '/how-it-works'

const h2 = { fontSize: '1.15rem', margin: '.2em 0' }

export default function How({ data }) {
  return (
    <main id="main" className="wrap page">
      <Head title="How it works: LinkedIn posts, done for you | Sync" desc="From a quick call to posts on your LinkedIn: tell us your projects, approve each draft, and we schedule it. You stay in control of every post." index jsonLd={data.jsonLd} />
      <h1>How it works</h1>
      <p className="lead">Six steps, from your first message to your first post.</p>
      <ol className="timeline">
        <li><h2 style={h2}>Send an enquiry</h2><p>Fill the form. A member of our team will call or WhatsApp you within a day.</p></li>
        <li><h2 style={h2}>Create your account</h2><p>Sign up on the site yourself and log in whenever you like. No waiting for us to send you anything.</p></li>
        <li><h2 style={h2}>Tell us about yourself</h2><p>A short form: projects, work, wins, skills, the tone you like and topics to avoid. You connect your LinkedIn once, yourself. New to LinkedIn? You create the account on the call and we write your profile.</p></li>
        <li><h2 style={h2}>We draft your posts</h2><p>We write from your real work and put each draft on your calendar.</p></li>
        <li><h2 style={h2}>You approve or ask for changes</h2><p>Read every post. Approve it, or tell us what to fix and we send it back. You get at least a day. No reply means it goes out as planned; any remark puts it on hold.</p></li>
        <li><h2 style={h2}>It goes live</h2><p>Approved posts are published to your LinkedIn on the scheduled date.</p></li>
      </ol>
      <p><Link className="btn hl" to="/enquire">Talk to us</Link></p>
    </main>
  )
}
