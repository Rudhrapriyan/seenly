// public/faq.html
import { useRef } from 'react'
import { Link } from 'react-router-dom'
import { Head } from '../../components.jsx'

export const path = '/faq'

export default function Faq({ data }) {
  const { faqs, topics } = data
  const list = useRef(null), empty = useRef(null)
  // Filter questions as you type; matching ones open so the answer is right there.
  const filter = e => {
    const term = e.target.value.trim().toLowerCase()
    let any = false
    list.current.querySelectorAll('.faq-group').forEach(g => {
      let shown = 0
      g.querySelectorAll('details').forEach(d => {
        const hit = !term || d.textContent.toLowerCase().includes(term)
        d.hidden = !hit; d.open = !!term && hit; if (hit) shown++
      })
      g.hidden = shown === 0; if (shown) any = true
    })
    empty.current.style.display = any ? 'none' : 'block'
  }
  return (
    <main id="main">
      <Head title="FAQ: LinkedIn posts and profile setup | Sync" desc="Is it only for students? Can you set up LinkedIn from scratch? Do you need my password? Answers to common questions about Sync." index jsonLd={data.jsonLd} />
      <div className="faq-head">
        <div className="wrap">
          <h1>Questions, answered</h1>
          <p className="lead">How posting works, what we need from you, and what we never ask for.</p>
          <div className="faq-search">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-3.5-3.5" /></svg>
            <label htmlFor="q" className="sr">Search questions</label>
            <input id="q" type="search" placeholder="Search, e.g. password, payment, new account" autoComplete="off" onInput={filter} />
          </div>
        </div>
      </div>

      <div className="wrap faq-layout">
        <aside className="faq-side">
          <nav className="faq-nav" aria-label="Topics">
            {topics.map((t, i) => <a key={t} href={'#topic-' + i}>{t}</a>)}
          </nav>
          <div className="faq-help">
            <p><strong>Still stuck?</strong> Ask us directly. We reply within a day.</p>
            <Link className="btn hl sm" to="/enquire">Talk to us</Link>
          </div>
        </aside>

        <div ref={list}>
          <p className="faq-empty" id="faq-empty" ref={empty}>No question matches that. <Link to="/enquire">Ask us instead.</Link></p>
          {topics.map((t, i) => (
            <section className="faq-group" key={t} id={'topic-' + i} aria-labelledby={'th-' + i}>
              <h2 id={'th-' + i}>{t}</h2>
              {faqs.filter(f => f.topic === t).map(f => <details key={f.q}><summary>{f.q}</summary><p>{f.a}</p></details>)}
            </section>
          ))}
        </div>
      </div>
    </main>
  )
}
