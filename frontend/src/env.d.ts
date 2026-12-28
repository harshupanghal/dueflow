/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Google OAuth web client ID; empty hides Google sign-in. */
  readonly VITE_GOOGLE_CLIENT_ID?: string
  /** Google API key for the file window of Google Drive; empty hides choosing from Drive. */
  readonly VITE_GOOGLE_API_KEY?: string
}
