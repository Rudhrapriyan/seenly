// admin/payments.html
import { Fragment, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Form, fmt, useSession } from '../../api.jsx'
import { Flash, Head } from '../../components.jsx'

export const path = '/admin/payments'

/** The record form. Prefills amount and months from the chosen plan, less the referral discount and any credit applied;
 *  staff can still change both (the template's inline script). */
function RecordForm({ data }) {
  const [addonHidden, setAddonHidden] = useState(false)
  const fill = () => {
    const f = document.getElementById('planId')?.form
    const o = f?.planId.selectedOptions[0]
    if (!o) return
    // 15 posts a month is the cap, so the add-on can't be sold on plans already at it
    const full = +o.dataset.posts + data.addonPosts > 15
    setAddonHidden(full)
    if (full) f.addon.checked = false
    f.months.value = o.dataset.months
    const months = +o.dataset.months, extra = f.addon.checked ? data.addonPrice * months : 0
    const less = (data.discount || 0) + (f.useCredit && f.useCredit.checked ? data.credit || 0 : 0)
    f.amount.value = Math.max(0, o.dataset.price - less + extra)
  }
  useEffect(fill, [])
  return (
    <Form action="/admin/payments" className="panel" style={{ marginTop: 16 }}>
      <h2 style={{ marginTop: 0 }}>Record an in-person payment</h2>
      {data.discount > 0 && <p className="flash ok">Referred student, first payment: take ₹<span>{data.discount}</span> off month 1.</p>}
      <input type="hidden" name="studentId" value={data.student} />
      <input type="hidden" name="formToken" value={data.formToken} />
      <div className="grid2">
        <div><label htmlFor="planId">Plan</label><select id="planId" name="planId" required onChange={fill}>
          {data.allPlans.map(p => <option key={p.id} value={p.id} data-months={p.months} data-price={p.now_price} data-posts={p.posts_per_month}>
            {p.name + ' ₹' + p.now_price + (p.months > 1 ? ' / ' + p.months + ' months' : '/month') + (p.sold_out ? ' (offer seats full)' : '')}</option>)}</select></div>
        <div><label htmlFor="amount">Amount received ₹</label><input id="amount" name="amount" type="number" min="0" required /></div>
        <div><label htmlFor="method">Method</label><select id="method" name="method"><option value="cash">Cash</option><option value="upi">UPI</option></select></div>
        <div><label htmlFor="paidOn">Date</label><input id="paidOn" name="paidOn" type="date" defaultValue={data.today} required /></div>
        <div><label htmlFor="months">Months covered</label><input id="months" name="months" type="number" min="1" defaultValue="1" required /></div>
        <div><label htmlFor="reference">Reference (UPI ref, receipt no.)</label><input id="reference" name="reference" maxLength={200} /></div>
      </div>
      <label className="check" id="addon-row" hidden={addonHidden}><input type="checkbox" name="addon" value="true" id="addon" onChange={fill} />
        <span>{`Add ${data.addonPosts} extra posts a month (+₹${data.addonPrice}/month)`}</span></label>
      {data.credit > 0 && <p><label style={{ display: 'inline', fontWeight: 400 }}><input type="checkbox" name="useCredit" value="true" id="useCredit" defaultChecked onChange={fill} />
        {' '}Apply ₹<span>{data.credit}</span> referral credit (take that much less in cash)</label></p>}
      <p><button id="record">Record payment</button></p>
    </Form>
  )
}

export default function Payments({ data }) {
  const { can } = useSession()
  const edit = can?.payments === 'edit'
  const nav = useNavigate()
  const [open, setOpen] = useState({})
  const student = data.student ?? ''
  return (
    <main id="main" className="wrap">
      <Head title="Payments | Sync" desc="Payments" />
      <h1>Payments</h1>
      <Flash />

      <form method="get" className="filters" onSubmit={e => e.preventDefault()}>
        <div><label htmlFor="student">Student</label>
          <select id="student" name="student" value={String(student)} onChange={e => nav('/admin/payments' + (e.target.value ? '?student=' + e.target.value : ''))}>
            <option value="">All students</option>
            {data.students.map(s => <option key={s.id} value={s.id}>{s.name + ' (' + s.ref_code + ')'}</option>)}</select></div>
      </form>

      {data.student != null && edit && <RecordForm key={data.formToken} data={data} />}

      <h2>History</h2>
      <div className="table"><table>
        <thead><tr><th>Date</th><th>Student</th><th>Amount</th><th>Method</th><th>Months</th><th>Credit</th><th>Reference</th><th>By</th><th></th></tr></thead>
        <tbody>
          {!data.rows.length && <tr><td className="empty" colSpan={9}>No payments.</td></tr>}
          {data.rows.map(p => (
            <Fragment key={p.id}>
              <tr>
                <td className="nowrap">{fmt(p.paid_on, 'd MMM yyyy')}</td><td>{p.student}</td><td>{'₹' + p.amount}</td><td>{p.method}</td>
                <td>{p.months_covered}</td><td>{p.credit_used > 0 ? '₹' + p.credit_used : ''}</td><td>{p.reference}</td><td>{p.recorded}</td>
                <td>{p.refunded ? <span className="st st-failed">Refunded</span> : null}
                  {!p.refunded && edit && <>
                    <button type="button" className="ghost sm" aria-controls={'edit-' + p.id} aria-expanded={!!open[p.id]} onClick={() => setOpen({ ...open, [p.id]: !open[p.id] })}>Edit</button>
                    <Form action={`/admin/payments/${p.id}/refund`} confirm="Mark this payment as refunded?">
                      <input type="hidden" name="student" value={student} /><button className="ghost sm">Refund</button></Form></>}</td>
              </tr>
              {!p.refunded && edit && <tr id={'edit-' + p.id} hidden={!open[p.id]}>
                <td colSpan={9}><Form className="grid2" action={`/admin/payments/${p.id}/edit`}>
                  <input type="hidden" name="student" value={student} />
                  <div><label htmlFor={'d' + p.id}>Date</label><input id={'d' + p.id} name="paidOn" type="date" defaultValue={p.paid_on} required /></div>
                  <div><label htmlFor={'a' + p.id}>Amount ₹</label><input id={'a' + p.id} name="amount" type="number" min="0" defaultValue={p.amount} required /></div>
                  <div><label htmlFor={'m' + p.id}>Method</label><select id={'m' + p.id} name="method" defaultValue={p.method}>
                    <option value="cash">Cash</option><option value="upi">UPI</option></select></div>
                  <div><label htmlFor={'r' + p.id}>Reference</label><input id={'r' + p.id} name="reference" maxLength={200} defaultValue={p.reference ?? ''} /></div>
                  <p><button>Save</button></p></Form></td>
              </tr>}
            </Fragment>
          ))}
        </tbody>
      </table></div>
    </main>
  )
}
