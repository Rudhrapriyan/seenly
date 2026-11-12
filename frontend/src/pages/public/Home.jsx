// public/home.html. Markup kept as it was: site.js animates it by class and data attributes.
import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { Head, Ledger } from '../../components.jsx'
import { EnquiryForm } from './Enquire.jsx'

export const path = '/'

export default function Home({ data }) {
  const { offer, reviews, faqs } = data
  // /r/CODE lands on /?ref=CODE#enquire: the section only exists once the data is in, so scroll to it then.
  useEffect(() => { if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView() }, [])
  return (
    <main id="main">
      <Head title="Sync — LinkedIn posts for students and professionals" desc="LinkedIn posts written from your real work, for college students and working professionals in India. New to LinkedIn? We set up your profile too. From ₹199/month." index jsonLd={data.jsonLd} />

      <div className="wrap">
        <section className="hero" aria-labelledby="h1">
          <div>
            <h1 id="h1">Your work deserves to be seen.</h1>
            <p className="lead">The project you shipped, the hackathon you won, the promotion you earned. We turn your real work into LinkedIn posts that sound like you, for students and working professionals. You read every one before it goes out. New to LinkedIn? We build your profile first.</p>
            <div className="hero-ctas">
              <a className="btn hl" href="#enquire">Talk to us</a>
              <Link className="btn ghost" to="/pricing">See plans</Link>
            </div>
            {offer && offer.seats_left != null && <p className="seatline">
              <span className="seats" aria-hidden="true">{Array.from({ length: offer.seats_total }, (_, i) => i + 1).map(n =>
                <i key={n} className={n <= offer.seats_total - offer.seats_left ? 'on' : ''} />)}</span>
              <strong>{`${offer.seats_left} of ${offer.seats_total} founding seats left`}</strong>
              <span className="muted">{` at ₹${offer.now_price}/month, locked in.`}</span>
            </p>}
          </div>

          <figure className="feedpost" aria-label="Example of a post waiting for a student's approval">
            <div className="fp-head">
              <div className="fp-av" aria-hidden="true">AR</div>
              <div><div className="fp-name">Ananya R.</div><div className="fp-meta">3rd year CSE, CEG Chennai</div></div>
            </div>
            <div className="fp-body">
              <p>Our campus bus app started because I missed the 8:10 bus four times in one week.</p>
              <p>48 hours at the college hackathon later, it tracks every bus on a map, and 600 students opened it in the first week. We came second.</p>
              <p>Biggest lesson: ship the boring version first. <span className="fp-tag">#hackathon #flutter</span></p>
            </div>
            <figcaption className="fp-approve">
              <div className="row fp-choose" aria-hidden="true">
                <span className="btn go" style={{ background: 'var(--go)', borderColor: 'var(--go)' }}>Approve</span>
                <span className="btn ghost">Request changes</span>
              </div>
              <p className="fp-done"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>Approved. Scheduled for Wed 10:00 AM.</p>
              <p className="fp-deadline"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>
                No reply by Tue 10:00 AM? It still goes out on time.</p>
            </figcaption>
          </figure>
        </section>
      </div>

      <section className="band tint" aria-labelledby="problem">
        <div className="wrap split">
          <div>
            <h2 id="problem" className="reveal">Good work, zero views.</h2>
            <p className="lead">Recruiters, hiring managers and clients look you up before they call. What they find is a photo and a list of skills, or no profile at all.</p>
          </div>
          <ul className="ruled" data-stagger="">
            <li><b>Your best work stays invisible</b>The project sits on GitHub, the launch stays in the team channel.</li>
            <li><b>Writing about yourself feels awkward</b>So you post nothing, and the people who post get noticed.</li>
            <li><b>The next step is coming</b>Placements, a job switch, a promotion. Three months of steady posts beats one big post the week before.</li>
          </ul>
        </div>
      </section>

      <section className="band growth" aria-labelledby="growth" data-growth="">
        <div className="growth-track">
          <div className="growth-stick">
            <div className="wrap split">
              <div>
                <h2 id="growth">Three posts a week. Twelve weeks. Watch it add up.</h2>
                <p className="lead">One post rarely changes anything. Showing up every week does: more people see your work, then look you up, then reach out.</p>
                <dl className="gstats">
                  <div><dt>Impressions</dt><dd data-to="18600">18,600</dd></div>
                  <div><dt>Profile views</dt><dd data-to="940">940</dd></div>
                  <div><dt>Connection requests</dt><dd data-to="126">126</dd></div>
                </dl>
                <p className="small muted">An illustrative 12 weeks, not a promise. Your numbers depend on your field, your network and your work.</p>
              </div>
              <figure className="gchart" aria-label="Illustrative chart: LinkedIn impressions rising week by week over 12 weeks">
                <div className="gchart-head"><b>Post impressions</b><span className="gweek">Week 12</span></div>
                <svg viewBox="0 0 600 260" preserveAspectRatio="none" aria-hidden="true">
                  <path className="ggrid" d="M0 75H600M0 130H600M0 185H600M0 240H600" />
                  <path className="garea" d="M0 240 L54.5 235.9 L109.1 229.4 L163.6 219.9 L218.2 205.7 L272.7 190.3 L327.3 173.8 L381.8 150.1 L436.4 124.1 L490.9 93.3 L545.5 59 L600 20 V240Z" />
                  <path className="gline" pathLength="1" d="M0 240 L54.5 235.9 L109.1 229.4 L163.6 219.9 L218.2 205.7 L272.7 190.3 L327.3 173.8 L381.8 150.1 L436.4 124.1 L490.9 93.3 L545.5 59 L600 20" />
                </svg>
                <ul className="gnotes">
                  <li data-at=".2"><b>Week 2</b>Your hackathon post got 38 reactions.</li>
                  <li data-at=".45"><b>Week 5</b>A senior from your college shared your project.</li>
                  <li data-at=".7"><b>Week 8</b>A recruiter viewed your profile.</li>
                  <li data-at=".92"><b>Week 11</b>New message: "Are you open to an interview?"</li>
                </ul>
              </figure>
            </div>
          </div>
        </div>
      </section>

      <section className="band" aria-labelledby="start">
        <div className="wrap split">
          <h2 id="start" className="reveal">Already on LinkedIn, or starting from zero. Both work.</h2>
          <ul className="ruled" data-stagger="">
            <li><b>You have an account</b>Send us the link. You connect it once from your phone through a secure link, the same as "Sign in with LinkedIn" on any app.</li>
            <li><b>You don't have one yet</b>You create it on our call, on your own phone. We write the headline, about section, experience and skills with you, then the posts start. That's the Fresh start plan.</li>
            <li><b>Student or working professional</b>Students get noticed for internships and placements. Professionals for the next role, clients, or a name in their field.</li>
          </ul>
        </div>
      </section>

      <section className="story" aria-labelledby="how" data-story="">
        <div className="story-pin">
          <div className="wrap story-head">
            <h2 id="how">How it works</h2>
            <p className="lead"><b>1. Tell us what you've done.</b> A short form and a 15-minute call: projects, work, wins, and how you like to sound. No LinkedIn yet? You create it on the call and we write the whole profile.</p>
            <p className="story-more"><Link to="/how-it-works">All 6 steps, from enquiry to first post</Link></p>
          </div>
          <div className="wrap story-slot">
            <div className="story-panel">
              <div className="story-title a"><h3>2. Check each post</h3><p>Drafts land on your calendar. Approve, or tell us what to change. We edit until it's right.</p></div>
              <div className="story-title b"><h3>3. Get seen</h3><p>Posts go live on your LinkedIn a few times a week. You connect your account yourself.</p></div>
              <div className="story-track" aria-hidden="true" />
            </div>
          </div>
        </div>
      </section>

      <section className="band" aria-labelledby="clock">
        <div className="wrap">
          <h2 id="clock" className="reveal">You stay in charge. You don't have to babysit it.</h2>
          <p className="lead">Busy week? Exams? Client deadline? Your posts still go out. Every draft gives you at least a day to reply. And when you have nothing new to share, we write about your field, pointed at your goal: the placement, the switch, the clients.</p>
          <div className="clock">
            <span className="clock-bar" aria-hidden="true" />
            <div><span className="when">Monday 10 AM</span>A new draft lands on your calendar and in your email.</div>
            <div><span className="when">Until Tuesday 10 AM</span>Approve it, ask for changes, or leave a comment. Any remark puts it on hold until you're happy.</div>
            <div className="last"><span className="when">Wednesday 10 AM</span>No reply? It goes out as planned. Approved posts go out on time, too.</div>
          </div>
        </div>
      </section>

      <section className="band tint" aria-labelledby="plans">
        <div className="wrap">
          <h2 id="plans" className="reveal">Plans for students and professionals</h2>
          <p className="lead">Pay in person, by cash or UPI. No card, no auto-debit.</p>
          <Ledger plans={data.plans} addon={data.addon} />
        </div>
      </section>

      {reviews.length > 0 && <section className="band tint" aria-labelledby="reviews">
        <div className="wrap">
          <h2 id="reviews" className="reveal">What our clients say</h2>
          <div className="reviews" data-stagger="">
            {reviews.map((r, i) => (
              <figure className="review" key={i}>
                <div className="rstars" aria-label={r.rating + ' out of 5 stars'} role="img">{'★'.repeat(r.rating) + '☆'.repeat(5 - r.rating)}</div>
                <blockquote>{r.body}</blockquote>
                <figcaption>{r.shown_as}</figcaption>
              </figure>
            ))}
          </div>
        </div>
      </section>}

      <section className="band" aria-labelledby="refer">
        <div className="wrap split">
          <div>
            <h2 id="refer" className="reveal">Bring a friend. You both save.</h2>
            <p>Every student gets a code: first name plus the last 4 digits of their phone.</p>
            <div className="ticket" aria-label="Example referral code"><span className="small muted">Code</span><b>RAVI4821</b></div>
          </div>
          <ul className="ruled" data-stagger="">
            <li><b>Your friend gets ₹50 off</b>their first month.</li>
            <li><b>You get 10% of their first 3 payments</b>as credit, once they stay 3 months.</li>
            <li><b>Up to 5 rewards a month</b>Only paying students count. Refunds and self-referrals don't.</li>
          </ul>
        </div>
      </section>

      <section className="band tint" aria-labelledby="faq">
        <div className="wrap" style={{ maxWidth: 860 }}>
          <h2 id="faq">Questions</h2>
          {faqs.map(f => <details key={f.q}><summary>{f.q}</summary><p>{f.a}</p></details>)}
          <p style={{ marginTop: 20 }}><Link to="/faq">All questions</Link></p>
        </div>
      </section>

      <section id="enquire" className="enquire" aria-labelledby="enq">
        <div className="wrap">
          <h2 id="enq">Talk to us</h2>
          <p className="lead">Leave your details. A member of our team will call or WhatsApp you within a day.</p>
          <EnquiryForm form={data.form} plans={data.plans} />
        </div>
      </section>
    </main>
  )
}
