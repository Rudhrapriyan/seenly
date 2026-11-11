// AccountController.start: where the installed app opens (manifest start_url). No template: it only redirects.
import { Navigate } from 'react-router-dom'

export const path = '/start'
export const layout = 'none'

export default function Start({ data }) {
  return <Navigate to={data.redirect} replace />
}
