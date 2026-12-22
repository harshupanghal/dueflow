/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Google OAuth web client ID; empty hides Google sign-in. */
  readonly VITE_GOOGLE_CLIENT_ID?: string
}
