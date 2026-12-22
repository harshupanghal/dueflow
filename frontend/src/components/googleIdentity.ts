// Google's sign-in script (Google Identity Services), loaded once and only by the pages that show
// the Google button (U12 functional spec). Nothing here stores the identity token.

const SCRIPT_URL = 'https://accounts.google.com/gsi/client'

interface CredentialResponse {
  credential?: string
}

export interface GoogleIdentity {
  initialize(options: { client_id: string; callback: (r: CredentialResponse) => void }): void
  renderButton(parent: HTMLElement, options: Record<string, unknown>): void
}

declare global {
  interface Window {
    google?: { accounts?: { id?: GoogleIdentity } }
  }
}

let loading: Promise<GoogleIdentity> | null = null

export function googleClientId(): string {
  return (import.meta.env.VITE_GOOGLE_CLIENT_ID ?? '').trim()
}

/** Resolves with Google's sign-in API; rejects if the script cannot be loaded. */
export function loadGoogleIdentity(): Promise<GoogleIdentity> {
  const ready = window.google?.accounts?.id
  if (ready) return Promise.resolve(ready)
  loading ??= new Promise<GoogleIdentity>((resolve, reject) => {
    const script = document.createElement('script')
    script.src = SCRIPT_URL
    script.async = true
    script.onload = () => {
      const api = window.google?.accounts?.id
      if (api) resolve(api)
      else reject(new Error('Google sign-in did not load'))
    }
    script.onerror = () => {
      loading = null // a later visit may try again
      reject(new Error('Google sign-in did not load'))
    }
    document.head.appendChild(script)
  })
  return loading
}
