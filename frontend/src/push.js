// Web push on this device (push.js in the Java app). The header bar, the setup page and Profile all use SyncPush.
import { HEADERS } from './api.jsx'

const store = (k, v) => {
  try { if (v === undefined) return localStorage.getItem(k); if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v) } catch { return null }
}
const ua = navigator.userAgent
const ios = /iPhone|iPad|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
const installed = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true
const supported = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window
let key = null

// Registered on every page (not only when subscribing): Android needs it to offer "Install app".
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {})

const send = (url, body) => fetch('/api' + url, { method: 'POST', headers: { ...HEADERS, 'Content-Type': 'application/json' }, credentials: 'same-origin', body: JSON.stringify(body) })
const subscription = () => supported ? navigator.serviceWorker.getRegistration().then(r => (r ? r.pushManager.getSubscription() : null)) : Promise.resolve(null)
// register() resolves before the worker is active; subscribing then fails on a first visit, so wait for ready.
const subscribe = () => navigator.serviceWorker.ready
  .then(reg => reg.pushManager.getSubscription().then(s => s || reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key })))
  .then(sub => send('/notifications/push', sub))

export const SyncPush = {
  ios, android: /Android/.test(ua), installed, supported, installPrompt: null, store,
  setKey(k) { if (k) key = Uint8Array.from(atob(k.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0)) },
  /** 'on' | 'off' | 'blocked' | 'needs-install' (iPhone/iPad not added to Home Screen) | 'unsupported' */
  state() {
    if (!supported) return Promise.resolve(ios && !installed ? 'needs-install' : 'unsupported')
    if (Notification.permission === 'denied') return Promise.resolve('blocked')
    return subscription().then(s => (s && Notification.permission === 'granted' ? 'on' : 'off'))
  },
  turnOn() {
    store('push-off', null)
    return Notification.requestPermission().then(p => (p === 'granted' ? subscribe().then(() => 'on') : p === 'denied' ? 'blocked' : 'off'))
  },
  turnOff() {
    store('push-off', '1') // so the "keep this device linked" step doesn't switch it back on
    return subscription().then(s => s && send('/notifications/push/remove', { endpoint: s.endpoint }).then(() => s.unsubscribe())).then(() => 'off')
  },
  /** Sends a test to every device of this user. Resolves to how many devices. */
  test: () => send('/notifications/push/test', {}).then(r => r.json()).then(j => j.devices),
  /** Shared computer: logging out unsubscribes this device. */
  beforeLogout() {
    try { sessionStorage.removeItem('push-ok') } catch {}
    return subscription().then(s => s && send('/notifications/push/remove', { endpoint: s.endpoint }).then(() => s.unsubscribe())).catch(() => {})
  },
  /** What the header bar should do on this page: null | 'ask' | 'ios-install' | 'setup' (first launch of the installed app). */
  barMode(path) {
    const onSetup = path === '/notifications/setup'
    if (installed && !onSetup && !store('push-setup-seen') && (!supported || Notification.permission === 'default')) {
      store('push-setup-seen', '1'); return 'setup'
    }
    if (supported && Notification.permission === 'granted') {
      // Already allowed: make sure this device is linked to whoever is logged in now (unless they turned it off here).
      if (!store('push-off') && key) {
        try { if (!sessionStorage.getItem('push-ok')) subscribe().then(() => sessionStorage.setItem('push-ok', '1')) } catch { subscribe() }
      }
      return null
    }
    if (!onSetup && !store('push-later') && !store('push-off') && (supported ? Notification.permission === 'default' : ios && !installed)) return supported ? 'ask' : 'ios-install'
    return null
  },
}
addEventListener('beforeinstallprompt', e => { e.preventDefault(); SyncPush.installPrompt = e; document.dispatchEvent(new Event('sync-installable')) })
