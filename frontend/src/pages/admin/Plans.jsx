// admin/plans.html
import { Form, useSession } from '../../api.jsx'
import { Flash, Head } from '../../components.jsx'

export const path = '/admin/plans'

export default function Plans({ data }) {
  const { can } = useSession()
  const edit = can?.plans === 'edit'
  return (
    <main id="main" className="wrap">
      <Head title="Plans & offers | Sync" desc="Plans" />
      <h1>Plans &amp; offers</h1>
      <p className="muted">The website shows these right away. Offers stay honest: the struck-through price must be a price you really charge, seats left come from real sign-ups, and the countdown is the end date you set. After the end date the site shows the regular price again.</p>
      <Flash />

      {data.rows.map(p => (
        <Form key={p.id} action="/admin/plans" className="panel">
          <fieldset disabled={!edit}>
            <input type="hidden" name="id" value={p.id} />
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <h2 style={{ margin: 0 }}>{p.name}</h2>
              <span>
                {p.active ? <span className="st st-active">On the site</span> : <span className="st st-draft">Hidden</span>}
                {' '}{p.offer_live && <span className="tag">{`Offer live: ₹${p.now_price} instead of ₹${p.was_price}`}</span>}
                {' '}{p.seats_left != null && <span className="tag soft">{`${p.seats_left} of ${p.seats_total} seats left`}</span>}
              </span>
            </div>
            <div className="row">
              <div className="grow"><label htmlFor={'n' + p.id}>Name</label><input id={'n' + p.id} name="name" defaultValue={p.name} required /></div>
              <div><label htmlFor={'pp' + p.id}>Posts/month</label><input id={'pp' + p.id} name="postsPerMonth" type="number" min="1" max="15" defaultValue={p.posts_per_month} required /></div>
              <div><label htmlFor={'m' + p.id}>Months</label><input id={'m' + p.id} name="months" type="number" min="1" defaultValue={p.months} required /></div>
              <div><label htmlFor={'o' + p.id}>Order</label><input id={'o' + p.id} name="sortOrder" type="number" defaultValue={p.sort_order} /></div>
            </div>
            <div className="row">
              <div><label htmlFor={'pr' + p.id}>Price now ₹</label><input id={'pr' + p.id} name="price" type="number" min="0" defaultValue={p.price} required /></div>
              <div><label htmlFor={'rp' + p.id}>Regular price ₹ (struck through)</label><input id={'rp' + p.id} name="regularPrice" type="number" min="0" defaultValue={p.regular_price ?? ''} /></div>
              <div className="grow"><label htmlFor={'ol' + p.id}>Offer label</label><input id={'ol' + p.id} name="offerLabel" maxLength={60} defaultValue={p.offer_label ?? ''} placeholder="Launch offer, Founding batch..." /></div>
              <div><label htmlFor={'oe' + p.id}>Offer ends</label><input id={'oe' + p.id} name="offerEndsOn" type="date" defaultValue={p.offer_ends_on ?? ''} /></div>
              <div><label htmlFor={'st' + p.id}>Seats (blank = unlimited)</label><input id={'st' + p.id} name="seatsTotal" type="number" min="1" defaultValue={p.seats_total ?? ''} /></div>
            </div>
            <label htmlFor={'b' + p.id}>One line for the website</label><input id={'b' + p.id} name="blurb" defaultValue={p.blurb ?? ''} maxLength={200} />
            <div className="row">
              <label className="check"><input type="checkbox" name="active" value="true" defaultChecked={!!p.active} />Show on the site</label>
              <label className="check"><input type="checkbox" name="featured" value="true" defaultChecked={!!p.featured} />Highlight this plan</label>
            </div>
            {edit && <p className="actions"><button className="sm">Save plan</button></p>}
          </fieldset>
        </Form>
      ))}

      {edit && <Form action="/admin/plans" className="panel" onDone={(res, f) => res.redirect && f.reset()}>
        <h2>New plan</h2>
        <div className="row">
          <div className="grow"><label htmlFor="nn">Name</label><input id="nn" name="name" required /></div>
          <div><label htmlFor="npp">Posts/month</label><input id="npp" name="postsPerMonth" type="number" min="1" max="15" required /></div>
          <div><label htmlFor="npr">Price ₹</label><input id="npr" name="price" type="number" min="0" required /></div>
          <div><label htmlFor="nrp">Regular price ₹</label><input id="nrp" name="regularPrice" type="number" min="0" /></div>
          <div><label htmlFor="nm">Months</label><input id="nm" name="months" type="number" min="1" defaultValue="1" required /></div>
          <div><label htmlFor="no">Order</label><input id="no" name="sortOrder" type="number" defaultValue="10" /></div>
        </div>
        <label htmlFor="nb">One line for the website</label><input id="nb" name="blurb" maxLength={200} />
        <label className="check"><input type="checkbox" name="active" value="true" defaultChecked />Show on the site</label>
        <p className="actions"><button className="sm">Add plan</button></p>
      </Form>}
    </main>
  )
}
