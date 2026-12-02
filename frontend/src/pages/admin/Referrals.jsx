// admin/referrals.html
import { Link } from 'react-router-dom'
import { Form, fmt, useSession } from '../../api.jsx'
import { Flash, Head } from '../../components.jsx'

export const path = '/admin/referrals'

export default function Referrals({ data }) {
  const { can } = useSession()
  return (
    <main id="main" className="wrap">
      <Head title="Referrals | Sync" desc="Referrals" />
      <h1>Referral rewards</h1>
      <p className="muted">A reward appears once the referred student has 3 payments (or a 6-month plan 3 months old) that weren't refunded. Credit is normally applied when you record the referrer's next payment; use "Mark given" for anything settled another way.</p>
      <Flash />
      <div className="table"><table>
        <thead><tr><th>Referrer</th><th>Referred</th><th>Reward</th><th>Due since</th><th>Given</th><th></th></tr></thead>
        <tbody>
          {!data.rows.length && <tr><td className="empty" colSpan={6}>No rewards yet.</td></tr>}
          {data.rows.map(r => (
            <tr key={r.id}>
              <td><Link to={`/admin/students/${r.referrer_id}`}>{r.referrer}</Link></td>
              <td><Link to={`/admin/students/${r.referred_id}`}>{r.referred}</Link></td>
              <td>{'₹' + r.amount}</td><td className="nowrap">{fmt(r.due_on, 'd MMM yyyy')}</td><td className="nowrap">{fmt(r.given_on, 'd MMM yyyy')}</td>
              <td>{r.given_on == null && can?.referrals === 'edit' && <Form action={`/admin/referrals/${r.id}/given`}>
                <button className="ghost sm">Mark given</button></Form>}</td>
            </tr>
          ))}
        </tbody>
      </table></div>
    </main>
  )
}
