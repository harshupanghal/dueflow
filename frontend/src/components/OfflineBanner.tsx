import Alert from '@mui/material/Alert'
import { useSyncExternalStore } from 'react'

function subscribe(onChange: () => void) {
  window.addEventListener('online', onChange)
  window.addEventListener('offline', onChange)
  return () => {
    window.removeEventListener('online', onChange)
    window.removeEventListener('offline', onChange)
  }
}

const isOnline = () => navigator.onLine

/** A persistent banner while the browser is offline; nothing while online. */
export function OfflineBanner() {
  const online = useSyncExternalStore(subscribe, isOnline)
  if (online) return null
  return (
    <Alert severity="warning" role="status" data-testid="offline-banner">
      You are offline. Changes are turned off until the connection returns.
    </Alert>
  )
}
