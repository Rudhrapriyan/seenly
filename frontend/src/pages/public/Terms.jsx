// public/terms.html
import { Head } from '../../components.jsx'

export const path = '/terms'

export default function Terms() {
  return (
    <main id="main" className="wrap page prose">
      <Head title="Terms of service | Sync" desc="The terms for using Sync: plans, payments, approvals, refunds and what we can and can’t promise about LinkedIn." index />
      <h1>Terms of service</h1>
      <p className="muted">Last updated: 31 October 2026.</p>
      <h2>The service</h2>
      <p>We write LinkedIn posts from information you give us, show each one to you, and publish only the posts you approve. You are responsible for making sure what you tell us is true.</p>
      <h2>Plans and payment</h2>
      <p>Plans are paid in person, by cash or UPI, and start on the day you pay. Monthly plans renew only when you pay again. Each plan has a monthly post limit; unused posts don't carry over.</p>
      <h2>Refunds</h2>
      <p>If we haven't published any post in your current period, we'll refund that period's payment on request. Referral rewards earned from a refunded payment are cancelled.</p>
      <h2>Approval and automatic posting</h2>
      <p>Every post is shown to you before it is published, with a reply deadline at least 24 hours away. You can approve it, ask for changes, or leave a comment. A post you approve, or one you don't reply to by the deadline, is published under your name at its scheduled time. A post with your request for changes or a comment from you is never published automatically. You can turn off automatic posting by telling us; then only posts you approve go out.</p>
      <h2>No guarantees about results</h2>
      <p>We can't promise views, followers, interviews or jobs. LinkedIn controls who sees your posts.</p>
      <h2>Ending the service</h2>
      <p>You can stop any time. We may stop working with anyone who asks us to post false or harmful content.</p>
      <h2>Contact</h2>
      <p><a href="mailto:hello@seenly.in">hello@seenly.in</a></p>
    </main>
  )
}
