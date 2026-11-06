import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev: the React app on :5173, everything server-side proxied to FastAPI on :8091.
const api = 'http://localhost:8091'
export default defineConfig({
  plugins: [react()],
  server: { proxy: Object.fromEntries(['/api', '/bot', '/mcp', '/r/', '/robots.txt', '/sitemap.xml', '/healthz', '^/connect/[^/]+/go', '/uploads/'].map(p => [p, api])) },
})
