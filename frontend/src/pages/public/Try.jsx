// public/try.html
import { Head, Ledger } from '../../components.jsx'
import { EnquiryForm } from './Enquire.jsx'

export const path = '/try'

export default function Try({ data }) {
  return (
    <main id="main">
      <Head title="Sync — LinkedIn posts from your real work, on your say" desc="We write LinkedIn posts from your real work. Nothing goes out unless you tap Approve. A mini project and one hackathon is enough to start." index jsonLd={data.jsonLd} />

      <div className="wrap">
        <section className="hero" aria-labelledby="h1">
          <div>
            <h1 id="h1">Nothing goes out unless you tap Approve.</h1>
            <p className="lead">Sync writes LinkedIn posts for you from your real work: projects, internships, hackathons, a promotion. We write it, you read it, and we edit until it sounds like you.</p>
            <div className="hero-ctas">
              <a className="btn hl" href="#enquire">Talk to us</a>
              <a className="btn ghost" href="#plans">See plans</a>
            </div>
          </div>

          <figure className="feedpost" aria-label="Example of a post waiting for approval">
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
              <div className="row" aria-hidden="true">
                <span className="btn go" style={{ background: 'var(--go)', borderColor: 'var(--go)' }}>Approve</span>
                <span className="btn ghost">Request changes</span>
              </div>
              <p className="fp-deadline">Nothing goes out until you tap Approve.</p>
            </figcaption>
          </figure>
        </section>
      </div>

      <section className="band tint" aria-labelledby="enough">
        <div className="wrap split">
          <h2 id="enough" className="reveal">A mini project and one hackathon is enough to start.</h2>
          <ul className="ruled" data-stagger="">
            <li><b>A 15-minute call</b>We learn what you've done and how you talk. We ask the questions, so you don't need to know what to write.</li>
            <li><b>It sounds like you</b>No hype about work you didn't do. Ask for changes on any post and we edit until it's right.</li>
            <li><b>Student or working professional</b>Placements, internships, a job switch, or just a profile that isn't empty.</li>
          </ul>
        </div>
      </section>

      <section className="band" aria-labelledby="charge">
        <div className="wrap split">
          <h2 id="charge" className="reveal">You stay in charge of your LinkedIn.</h2>
          <ul className="ruled" data-stagger="">
            <li><b>Nothing goes out unless you tap Approve</b>Auto-posting is off unless you switch it on.</li>
            <li><b>You pick the topics</b>Nothing about your current job goes up unless you want it to.</li>
            <li><b>We never see your password</b>You connect LinkedIn yourself through a secure link on your phone, and you can disconnect any time.</li>
          </ul>
        </div>
      </section>

      <section className="band tint" aria-labelledby="real">
        <div className="wrap split">
          <div>
            <h2 id="real" className="reveal">No gimmicks. Don't take our word for it.</h2>
            <p className="lead">No fake reviews, no countdown timers. Ask someone from your own college who has used it, or read one of their posts and judge for yourself.</p>
            <p><a className="btn ghost" href="https://wa.me/?text=Has%20anyone%20in%20our%20batch%20tried%20Sync%20for%20LinkedIn%20posts%3F%20https%3A%2F%2Fseenly.in%2Ftry" rel="noopener">Ask your batch on WhatsApp</a></p>
          </div>
          <ul className="ruled" data-stagger="">
            <li><b>"I can just use ChatGPT."</b>You can. ChatGPT writes what you tell it. We ask the questions on a call, so the post is about what you actually did, in the way you talk.</li>
            <li><b>"Posting feels cringe."</b>Fair. So no "thrilled to announce", no hype. If you wouldn't say it out loud to a friend, it doesn't go out.</li>
            <li><b>"Nobody I know uses it."</b>Then don't go first alone. Try it with a friend: your code gets them ₹50 off their first month.</li>
          </ul>
        </div>
      </section>

      <section id="plans" className="band" aria-labelledby="pricing">
        <div className="wrap">
          <h2 id="pricing" className="reveal">Plans</h2>
          <p className="lead">Pay by UPI or cash. Your plan starts the day you pay. Cancel any month.</p>
          <Ledger plans={data.plans} addon={data.addon} />
        </div>
      </section>

      <section id="enquire" className="enquire" aria-labelledby="enq">
        <div className="wrap">
          <h2 id="enq">Talk to us</h2>
          <p className="lead">Leave your details. We'll WhatsApp you within a day to book the 15-minute call.</p>
          <EnquiryForm form={data.form} plans={data.plans} />
        </div>
      </section>
    </main>
  )
}
