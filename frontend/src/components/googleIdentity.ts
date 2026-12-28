// Google's own scripts, loaded once and only by what needs them: the sign-in button (U12 functional
// spec) and choosing a file from Google Drive. Nothing here stores a token.

const SCRIPT_URL = 'https://accounts.google.com/gsi/client'

interface CredentialResponse {
  credential?: string
}

export interface GoogleIdentity {
  initialize(options: { client_id: string; callback: (r: CredentialResponse) => void }): void
  renderButton(parent: HTMLElement, options: Record<string, unknown>): void
}

interface TokenClientOptions {
  client_id: string
  scope: string
  callback: (r: { access_token?: string }) => void
  error_callback: (e: { type?: string }) => void
}

export interface GoogleAccounts {
  id?: GoogleIdentity
  oauth2?: { initTokenClient(options: TokenClientOptions): { requestAccessToken(): void } }
}

declare global {
  interface Window {
    google?: { accounts?: GoogleAccounts }
  }
}

const loading = new Map<string, Promise<void>>()

/** Resolves once the script has run; a failed one may be tried again. */
export function loadScript(src: string): Promise<void> {
  const known = loading.get(src)
  if (known) return known
  const script = document.createElement('script')
  const loaded = new Promise<void>((resolve, reject) => {
    script.src = src
    script.async = true
    script.onload = () => resolve()
    script.onerror = () => {
      loading.delete(src)
      reject(new Error('A script of Google did not load'))
    }
  })
  loading.set(src, loaded)
  document.head.appendChild(script)
  return loaded
}

export function googleClientId(): string {
  return (import.meta.env.VITE_GOOGLE_CLIENT_ID ?? '').trim()
}

/** Resolves with Google's sign-in API; rejects if the script cannot be loaded. */
export async function loadGoogleIdentity(): Promise<GoogleIdentity> {
  const ready = window.google?.accounts?.id
  if (ready) return ready
  await loadScript(SCRIPT_URL)
  const api = window.google?.accounts?.id
  if (!api) throw new Error('Google sign-in did not load')
  return api
}

/** Resolves with the part that asks a person for access to something of theirs. */
export async function loadGoogleAccess(): Promise<NonNullable<GoogleAccounts['oauth2']>> {
  if (!window.google?.accounts?.oauth2) await loadScript(SCRIPT_URL)
  const api = window.google?.accounts?.oauth2
  if (!api) throw new Error('Google sign-in did not load')
  return api
}
