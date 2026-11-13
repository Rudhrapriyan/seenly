// public/pricing.html
import { Link } from 'react-router-dom'
import { Head, Ledger } from '../../components.jsx'

export const path = '/pricing'

export default function Pricing({ data }) {
  return (
    <main id="main" className="wrap page">
      <Head title="Pricing: LinkedIn posts from ₹199/month | Sync" desc="Plans for students and professionals: 5, 10 or 15 LinkedIn posts a month, profile setup from scratch, a 6-month plan. Pay in person by cash or UPI." index jsonLd={data.jsonLd} />
      <h1>Pricing</h1>
      <p className="lead">Pick how often you want to show up on LinkedIn. Every plan includes drafting from your real work, a say on every post before it goes out, and scheduling.</p>
      <Ledger plans={data.plans} addon={data.addon} />
      <p className="muted small">Payment is in person, by cash or UPI. We start your plan the day you pay. 15 posts a month is the most we schedule for anyone, so your feed never looks like spam.</p>

      <section className="panel" style={{ marginTop: 40 }} aria-labelledby="refer">
        <h2 id="refer" style={{ marginTop: 0 }}>Referral offer</h2>
        <ul>
          <li>Your friend gets <strong>₹50 off</strong> their first month with your code.</li>
          <li>Once they stay 3 months, you get <strong>10% of their first 3 payments</strong> (10% of ₹2,499 on a 6-month plan) as credit on your next payment.</li>
          <li>Your code is your first name plus the last 4 digits of your phone, like RAVI4821.</li>
          <li>Only paying students can refer and be referred. Up to 5 rewards a month. Refunds and self-referrals don't count.</li>
        </ul>
      </section>
      <p style={{ marginTop: 24 }}><Link className="btn hl" to="/enquire">Talk to us</Link></p>
    </main>
  )
}
