// The Thymeleaf fragments (fragments.html) as components. Same markup and class names, so site.css styles them as before.
import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { cap, fmt, money, post, usePage, useSession } from './api.jsx'
import { SyncPush } from './push.js'

/** head(title, desc, path, index): sets the tab title and meta tags. */
export function Head({ title, desc, index = false, jsonLd }) {
  const { baseUrl } = useSession()
  const loc = useLocation()
  useEffect(() => {
    document.title = title || 'Sync'
    const meta = (attr, name, content) => {
      let el = document.head.querySelector(`meta[${attr}="${name}"]`)
      if (content == null) return el?.remove()
      if (!el) { el = document.createElement('meta'); el.setAttribute(attr, name); document.head.appendChild(el) }
      el.setAttribute('content', content)
    }
    meta('name', 'description', desc)
    meta('name', 'robots', index ? null : 'noindex, nofollow')
    const url = index && baseUrl ? baseUrl + loc.pathname : null
    for (const [k, v] of [['og:title', title], ['og:description', desc], ['og:url', url], ['og:type', 'website'], ['og:site_name', 'Sync'],
      ['og:locale', 'en_IN'], ['og:image', baseUrl && index ? baseUrl + '/img/og.png?v=2' : null]]) meta('property', k, index ? v : null)
    for (const [k, v] of [['twitter:card', 'summary_large_image'], ['twitter:title', title], ['twitter:description', desc]]) meta('name', k, index ? v : null)
    let canon = document.head.querySelector('link[rel=canonical]')
    if (url) { if (!canon) { canon = document.createElement('link'); canon.rel = 'canonical'; document.head.appendChild(canon) } canon.href = url } else canon?.remove()
    let ld = document.getElementById('jsonld')
    if (jsonLd) { if (!ld) { ld = document.createElement('script'); ld.type = 'application/ld+json'; ld.id = 'jsonld'; document.head.appendChild(ld) } ld.textContent = jsonLd } else ld?.remove()
  }, [title, desc, index, url_key(loc.pathname, baseUrl), jsonLd])
  return null
}
const url_key = (p, b) => p + (b || '')

export const LogoMark = () => (
  <svg className="mark" width="30" height="30" viewBox="0 0 64 64" aria-hidden="true">
    <rect width="64" height="64" rx="16" fill="#16205c" />
    <path d="M14 52H33a8 8 0 0 0 0-16H30a8 8 0 0 1 0-16H37L47 12M38 11L47 12L46 21" fill="none" stroke="#ffe14a" strokeWidth="7" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)

const Icon = ({ d, size = 20 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={d} /></svg>
)

/** Eye button on a password field: show/hide what was typed. Use instead of <input type="password">. */
