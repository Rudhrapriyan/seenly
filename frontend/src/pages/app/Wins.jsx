// app/wins.html (the progress board is also used on the dashboard: <Progress compact />)
import { Fragment, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { fmt, usePage, useSession } from '../../api.jsx'
import { Flash, Head } from '../../components.jsx'

export const path = '/app/wins'

const MEDAL = {
  star: <path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z" />,
  user: <g><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></g>,
  cert: <g><circle cx="12" cy="9" r="5.5" /><path d="M8.5 13.5 7 21l5-2.8 5 2.8-1.5-7.5" /></g>,
  flame: <path d="M12 22c4.2 0 7-2.9 7-6.8 0-4.6-4.2-6.6-4.9-11.2-2.9 1.9-4.6 4.8-4.4 7.9-1.1-.7-1.9-1.9-2.2-3.4C5.4 10.4 5 12.6 5 15.2 5 19.1 7.8 22 12 22z" />,
  up: <g><path d="M3 17l6-6 4 4 8-8" /><path d="M14 7h7v7" /></g>,
  feed: <g><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M7 9h10M7 13h10M7 17h6" /></g>,
  ten: <text x="12" y="16.5" textAnchor="middle" fontSize="12" fontWeight="800" fill="currentColor" stroke="none">10</text>,
}

// A new badge or level since this device last looked: confetti and a card. The first visit on a device only takes note.
function celebrate(b) {
  const key = 'sync-seen-' + b.dataset.who
  const now = { rank: +b.dataset.rank, badges: b.dataset.badges ? b.dataset.badges.split('|') : [] }
  let seen
  try { seen = JSON.parse(localStorage.getItem(key)); localStorage.setItem(key, JSON.stringify(now)) } catch { return }
  if (!seen) return
  const fresh = now.badges.filter(n => seen.badges.indexOf(n) < 0), up = now.rank > seen.rank
  if (!fresh.length && !up) return

  const d = document.createElement('dialog'); d.className = 'celebrate'
  const add = (tag, text, cls) => { const e = document.createElement(tag); e.textContent = text; if (cls) e.className = cls; d.appendChild(e); return e }
  const medal = fresh.length && b.querySelector(`.medal[data-name="${CSS.escape(fresh[0])}"]`)
  if (medal) { const m = medal.parentNode.cloneNode(true); m.className += ' earned pop'; m.querySelectorAll('.lock, b, small, a, .sr').forEach(x => x.remove()); d.appendChild(m) }
  else add('div', '🎉', 'pop big')
  add('p', fresh.length ? (fresh.length > 1 ? 'Badges unlocked' : 'Badge unlocked') : 'Level up', 'k')
  add('h2', fresh.length ? fresh.join(', ') : b.dataset.level)
  add('p', (fresh.length ? b.dataset.earned + ' of ' + b.dataset.of + ' badges.' : '') + (up ? ' You reached ' + b.dataset.level + '.' : '') + ' Keep sharing your wins.', 'muted')
  const ok = add('button', 'Nice!', 'hl'); ok.type = 'button'; ok.onclick = () => d.close()
  d.addEventListener('close', () => d.remove())

  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
    const box = document.createElement('div'), colors = ['#ffe14a', '#16205c', '#0b7a4b', '#2747b8', '#b3203a']
    box.className = 'confetti'; box.setAttribute('aria-hidden', 'true')
    for (let i = 0; i < 90; i++) {
      const c = document.createElement('i')
      c.style.left = Math.random() * 100 + '%'; c.style.background = colors[i % colors.length]
      c.style.animationDelay = Math.random() * 0.7 + 's'
      c.style.setProperty('--x', (Math.random() * 2 - 1) * 140 + 'px'); c.style.setProperty('--r', Math.random() * 900 + 'deg')
      box.appendChild(c)
    }
    d.appendChild(box); setTimeout(() => box.remove(), 4000)
  }
  document.body.appendChild(d); d.showModal()
}

/** progress(stats, compact): level, streak, posts and badges. */
