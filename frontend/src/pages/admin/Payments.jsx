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

