// notifications-setup.html: install, notification permission and a test, per device. Also the first screen of the installed app.
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useSession } from '../../api.jsx'
import { Head } from '../../components.jsx'
import { SyncPush as P } from '../../push.js'

export const path = '/notifications/setup'

const LABEL = { on: 'On ✓', off: 'Off', blocked: 'Blocked', 'needs-install': 'Off: add Sync to your Home Screen first (step 1)', unsupported: "This browser can't show notifications. Try Chrome." }

export default function NotificationsSetup() {
  const [q] = useSearchParams()
  const { vapidKey } = useSession()
  const [state, setState] = useState(null) // null = checking
  const [busy, setBusy] = useState(false)
  const [canInstall, setCanInstall] = useState(!!P.installPrompt && !P.installed)
  const [testResult, setTestResult] = useState('')

  const refresh = () => P.state().then(setState)
  useEffect(() => {
    P.setKey(vapidKey)
    refresh()
    const showInstall = () => { if (P.installPrompt && !P.installed) setCanInstall(true) }
    document.addEventListener('sync-installable', showInstall)
    return () => document.removeEventListener('sync-installable', showInstall)
  }, [vapidKey])

  const toggle = () => {
    setBusy(true)
    P.state().then(s => (s === 'on' ? P.turnOff() : P.turnOn())).then(setState, refresh).finally(() => setBusy(false))
  }
  const install = () => {
    P.installPrompt.prompt()
    P.installPrompt.userChoice.then(() => setCanInstall(false))
  }
  const test = () => {
    setTestResult('Sending…')
    P.test().then(n => setTestResult(n > 0 ? "Sent. It should pop up within a few seconds. Nothing? Check that your phone isn't on Do Not Disturb." : "This device isn't linked yet. Turn notifications off and on again."),
      () => setTestResult("Couldn't send. Check your connection and try again."))
  }
  const s = state
  // The device's own instructions open; the others stay folded.
  const mine = P.ios ? 'how-ios' : P.android ? 'how-android' : 'how-desktop'

  return (
    <main id="main" className="wrap" style={{ maxWidth: 640 }}>
      <Head title="Notifications | Sync" desc="Turn on notifications" />
      {q.has('installed') && <p className="flash ok">Sync is installed. One last step: turn on notifications so you never miss a post to approve or a reply from us.</p>}
      <h1>Notifications</h1>
      <p className="muted">Get a pop-up on this phone or computer when a post is ready for you, when we reply, and on festivals and your birthday. Each device is turned on separately.</p>

      <section className={s ? 'panel push-' + s : 'panel'} id="status-panel">
        <p style={{ margin: 0 }}>On this device: <strong id="push-state">{s ? LABEL[s] : 'checking…'}</strong></p>
      </section>

      <section className="panel setup-step" id="step-install">
        <h2><span className="stepn">1</span> Add Sync to your phone</h2>
        <p className="small muted" id="install-done" hidden={!P.installed}>Done: you're using the Sync app.</p>
        <div id="install-how" hidden={P.installed}>
          <p><button type="button" className="sm" id="install-btn" hidden={!canInstall} onClick={install}>Install Sync</button></p>
          <details id="how-android" open={mine === 'how-android' || undefined}>
            <summary>Android</summary>
            <ol className="small">
              <li>Open Sync in <strong>Chrome</strong>.</li>
              <li>Tap <strong>⋮</strong> (top right), then <strong>Install app</strong> or <strong>Add to Home screen</strong>.</li>
              <li>Open Sync from your home screen. Notifications also work in Chrome without installing.</li>
            </ol>
          </details>
          <details id="how-ios" open={mine === 'how-ios' || undefined}>
            <summary>iPhone or iPad</summary>
            <ol className="small">
              <li>Open Sync in <strong>Safari</strong>.</li>
              <li>Tap <strong>Share</strong> <span aria-hidden="true">(the square with an arrow)</span>, then <strong>Add to Home Screen</strong>, then <strong>Add</strong>.</li>
              <li>Open <strong>Sync from your Home Screen</strong> and come back to this page. iPhone only allows notifications from the Home Screen app (iOS 16.4 or newer).</li>
            </ol>
          </details>
          <details id="how-desktop" open={mine === 'how-desktop' || undefined}>
            <summary>Computer</summary>
            <p className="small">No need to install: notifications work in Chrome, Edge and Firefox. In Chrome or Edge you can also click the install icon in the address bar.</p>
          </details>
        </div>
      </section>

      <section className="panel setup-step" id="step-allow">
        <h2><span className="stepn">2</span> Allow notifications</h2>
        <p className="small" id="allow-hint" hidden={s === 'on'}>Tap the button, then <strong>Allow</strong> when your phone asks.</p>
        <p className="actions"><button type="button" id="push-toggle" className={s === 'on' ? 'ghost' : 'hl'} onClick={toggle}
          disabled={busy || !s || s === 'blocked' || s === 'needs-install' || s === 'unsupported'}>
          {s === 'on' ? 'Turn off on this device' : 'Turn on notifications'}</button></p>
        <div id="blocked-help" hidden={s !== 'blocked'} className="small">
          <p><strong>Notifications are blocked for Sync on this device.</strong> To allow them:</p>
          <ul>
            <li><strong>Android (Chrome):</strong> tap the icon left of the address, then <strong>Permissions</strong> → <strong>Notifications</strong> → <strong>Allow</strong>.</li>
            <li><strong>iPhone:</strong> Settings → <strong>Notifications</strong> → <strong>Sync</strong> → <strong>Allow Notifications</strong>.</li>
            <li><strong>Computer:</strong> click the icon left of the address, set <strong>Notifications</strong> to <strong>Allow</strong>.</li>
          </ul>
          <p>Then reload this page.</p>
        </div>
      </section>

      <section className="panel setup-step" id="step-test">
        <h2><span className="stepn">3</span> Check it works</h2>
        <p className="actions"><button type="button" className="ghost" id="push-test" disabled={s !== 'on'} onClick={test}>Send me a test notification</button></p>
        <p className="small" id="test-result" role="status">{testResult}</p>
      </section>

      <p className="actions"><Link className="btn ghost" to="/start">Done</Link></p>
    </main>
  )
}
