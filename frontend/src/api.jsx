// Talking to the FastAPI backend, and the page plumbing every page uses.
//
// A page is src/pages/**/<Name>.jsx exporting `path` (React Router pattern, same URL as the Java app) and a default
// component. Its data comes from GET /api + the page URL (the Thymeleaf model); usePage() returns it.
// Forms: <Form action="/admin/students/5"> posts its fields in the background to /api/admin/students/5 (like forms.js).
// The server answers {redirect, ok?, error?, ...flash}: same page → data reloads in place with the flash; other page →
// navigate there with the flash. {error} alone keeps the form as typed and shows the message.
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

export const HEADERS = { 'X-Requested-With': 'sync' }

export async function getJson(url) {
  const r = await fetch(url, { credentials: 'same-origin', cache: 'no-store' })
  const j = r.headers.get('content-type')?.includes('json') ? await r.json() : {}
  return { status: r.status, body: j }
}

/** POST fields to /api + path. data: FormData | object. Sends urlencoded (so the activity log sees the fields) unless a file is in it. */
