import Box from '@mui/material/Box'
import Divider from '@mui/material/Divider'
import { useEffect, useRef, useState } from 'react'
import { ErrorLine } from './Field'
import { googleClientId, loadGoogleIdentity } from './googleIdentity'

export const GOOGLE_INCOMPLETE = 'Google sign-in did not complete. Try again or use your email.'

/** "Continue with Google" and the line that leads to the email form, hidden when no Google client ID is built in. Google's own button gives
 *  an identity token, passed once to `onToken`; the page decides what to do with it. */
export function GoogleSignIn({
  otherwise = 'or with your email',
  onToken,
}: {
  otherwise?: string
  onToken: (idToken: string) => void
}) {
  const clientId = googleClientId()
  const slot = useRef<HTMLDivElement>(null)
  const latest = useRef(onToken)
  const [failed, setFailed] = useState(false)
  latest.current = onToken

  useEffect(() => {
    if (!clientId) return
    let live = true
    loadGoogleIdentity()
      .then((google) => {
        if (!live || !slot.current) return
        google.initialize({
          client_id: clientId,
          callback: (r) => (r.credential ? latest.current(r.credential) : setFailed(true)),
        })
        google.renderButton(slot.current, {
          type: 'standard',
          theme: 'outline',
          size: 'large',
          text: 'continue_with',
          width: slot.current.offsetWidth || 320,
        })
      })
      .catch(() => live && setFailed(true))
    return () => {
      live = false
    }
  }, [clientId])

  if (!clientId) return null
  return (
    <>
      <Box ref={slot} data-testid="google-signin" sx={{ minHeight: 44, mt: 3 }} />
      <ErrorLine message={failed ? GOOGLE_INCOMPLETE : null} />
      <Divider sx={{ my: 4, color: 'text.secondary', fontSize: '0.875rem' }}>{otherwise}</Divider>
    </>
  )
}
