// public/privacy.html
import { Head } from '../../components.jsx'

export const path = '/privacy'

export default function Privacy() {
  return (
    <main id="main" className="wrap page prose">
      <Head title="Privacy policy | Sync" desc="What Sync collects, why, who processes it for us, and how to delete your data. Written for the Digital Personal Data Protection Act, 2023." index />
      <h1>Privacy policy</h1>
      <p className="muted">Last updated: 10 November 2026. This policy follows India's Digital Personal Data Protection Act, 2023.</p>

      <h2>What we collect</h2>
      <ul>
        <li><strong>Contact details</strong> you send us: name, phone, email, college, year and branch.</li>
        <li><strong>Material for your posts</strong>: projects, internships, achievements, skills, tone and topics to avoid, and your LinkedIn profile URL.</li>
        <li><strong>Your posts</strong>, every version of them, and your comments and approvals.</li>
        <li><strong>Wins you share</strong>: what you tell us about your certificates, projects, internships and scores, and the photos and PDFs you attach. Only you and our team can see them.</li>
        <li><strong>Payment records</strong>: amount, date, cash or UPI, and a reference note. We never see card or bank details.</li>
        <li><strong>Your LinkedIn login, only if you choose to give it</strong>: the email and password you use for LinkedIn, entered by you on your profile page. It lets our team manage your profile and posts for you. It's optional, and you can change or remove it any time.</li>
        <li><strong>How you use this site</strong>: a random visitor id in a cookie, which plans you look at and for how long, your browser type, and, if you came through a client's referral link, your rough location (city) worked out from your IP address. We keep the IP address for one day. It isn't tied to your name unless you send us an enquiry or sign up, and if you don't, it is deleted after 180 days.</li>
      </ul>
      <p>We never ask for your email account's password.</p>

      <h2>Why we use it</h2>
      <p>To contact you about the service, write your posts, show them to you for approval, publish the ones you approve, and keep track of your plan and referral credit. We do not sell your data or use it for advertising.</p>

      <h2>Who processes it for us</h2>
      <ul>
        <li><strong>A third-party social media scheduling provider</strong> acts for Sync. It stores the posts you approve and your LinkedIn connection, and publishes the posts to your LinkedIn on schedule. You set up that connection yourself, on LinkedIn's own screen.</li>
        <li>Our email provider, to send you login links and updates.</li>
        <li>An IP location service (ipapi.co), sent only the IP address of someone opening a referral link, to show the city.</li>
        <li>Our hosting provider, which runs this website and its database in India or another country with adequate safeguards.</li>
      </ul>

      <h2>Your choices</h2>
      <ul>
        <li><strong>Disconnect any time.</strong> You can remove the LinkedIn connection from your LinkedIn settings (Settings → Data privacy → Permitted services), or ask us and we'll do it.</li>
        <li>Ask us for a copy of your data, to correct it, or to delete it. Write to the contact below.</li>
      </ul>

      <h2>When you leave</h2>
      <p>When you cancel, we stop all scheduled posts, delete the stored access to your posting account and close your Sync login straight away. Tell us to delete your saved LinkedIn login and we will. Changing your LinkedIn password also makes the saved one useless. We keep your post history and the wins you shared, with their photos and certificates, for 90 days, in case you come back or need a copy, and then delete them. Payment records are kept as long as tax law requires.</p>

      <h2>Security</h2>
      <p>Your Sync password is stored hashed. Your LinkedIn password, if you give it, and access keys for posting are encrypted. Only team members allowed to edit your account can see your LinkedIn login, and every change you make to your profile is recorded so we know what changed. The rest of your data is seen only by our team, and each team member sees only what their role needs.</p>

      <h2>Contact</h2>
      <p>Grievance officer: Sync, <a href="mailto:hello@seenly.in">hello@seenly.in</a>. We reply within 7 days.</p>
    </main>
  )
}
