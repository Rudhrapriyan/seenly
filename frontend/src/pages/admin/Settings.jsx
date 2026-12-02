// admin/settings.html
import { Form, useSession } from '../../api.jsx'
import { Flash, Head } from '../../components.jsx'

export const path = '/admin/settings'

/** One shared setting, as the template's th:if per key. */
function Field({ k, v }) {
  switch (k) {
    case 'admin_email': return <><label htmlFor="admin_email">Admin notification email</label>
      <input id="admin_email" name="admin_email" type="email" defaultValue={v} /><p className="muted small">New enquiries, feedback, failures and expiring plans go here.</p></>
    case 'posting_inbox': return <><label htmlFor="posting_inbox">Posting accounts inbox</label>
      <input id="posting_inbox" name="posting_inbox" type="email" defaultValue={v} required />
      <p className="muted small">Each student's posting account email is this inbox plus their code, e.g. seenly.posts+ravi4821@gmail.com.</p></>
    case 'auto_approve_hours': return <><label htmlFor="auto_approve_hours">Reply window (hours)</label>
      <input id="auto_approve_hours" name="auto_approve_hours" type="number" min="1" max="168" defaultValue={v} required />
      <p className="hint">Students always get at least this long to reply. With no reply and no remarks by then, the post is approved automatically. Keep the public copy in sync if you change it from 24.</p></>
    case 'addon_posts': return <><label htmlFor="addon_posts">Add-on: extra posts a month</label>
      <input id="addon_posts" name="addon_posts" type="number" min="1" max="10" defaultValue={v} required /></>
    case 'addon_price': return <><label htmlFor="addon_price">Add-on price ₹ a month</label>
      <input id="addon_price" name="addon_price" type="number" min="0" defaultValue={v} required />
      <p className="hint">Shown on the pricing page. The monthly cap never goes above 15.</p></>
    case 'default_post_time': return <><label htmlFor="default_post_time">Default post time</label>
      <input id="default_post_time" name="default_post_time" type="time" defaultValue={v} required /></>
    default: return null
  }
}

