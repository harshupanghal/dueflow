import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { api, beginSession, setCsrfToken, setUnauthorizedHandler } from './client'
import { hearOtherTabs, tellOtherTabs } from './otherTabs'
import type { GoogleBody, LoginBody, Me } from './types'

// Session state lives in memory only: nothing is written to browser storage, and the CSRF token is
// kept only in the client module. `sessionKey` changes on every reset so resource hooks drop data.
// Every sign-in, bootstrap and reset begins a new client session, so a late 401 from a request
// started earlier cannot end the session that replaced it.

export const SESSION_ENDED_NOTICE = 'Your session has ended. Sign in again.'

/** The ways into another workspace while signed in. */
const DOORS = {
  switch: '/v1/workspaces/switch',
  join: '/v1/workspaces/join',
  create: '/v1/workspaces',
  restore: '/v1/workspaces/restore',
}

interface SessionValue {
  me: Me | null
  loading: boolean
  sessionKey: number
  notice: string | null
  signIn: (body: LoginBody) => Promise<Me>
  signInWithGoogle: (body: GoogleBody) => Promise<Me>
  /** Goes into another workspace: a new session, and nothing kept from the one before. */
  enter: (door: keyof typeof DOORS, body: Record<string, string>) => Promise<Me>
  /** Runs a change that answers with who the person now is, and takes that over. */
  change: (request: () => Promise<Me>) => Promise<Me>
  signOut: () => Promise<void>
  resetAll: () => void
}

const SessionContext = createContext<SessionValue | null>(null)

export function SessionProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)
  const [loading, setLoading] = useState(true)
  const [sessionKey, setSessionKey] = useState(0)
  const [notice, setNotice] = useState<string | null>(null)
  const current = useRef<Me | null>(null)

  const resetAll = useCallback(() => {
    current.current = null
    beginSession()
    setCsrfToken(null)
    setMe(null)
    setSessionKey((k) => k + 1)
  }, [])

  // Stores a new identity; a different user or workspace first drops everything from the old one.
  const adopt = useCallback(
    (m: Me) => {
      const previous = current.current
      if (previous && (previous.userId !== m.userId || previous.workspaceId !== m.workspaceId))
        resetAll()
      current.current = m
      beginSession()
      setCsrfToken(m.csrfToken ?? null)
      setMe(m)
    },
    [resetAll],
  )

  // A 401 on any call ends a live session; with no session there is nothing to reset.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      if (!current.current) return
      resetAll()
      setNotice(SESSION_ENDED_NOTICE)
    })
    return () => setUnauthorizedHandler(null)
  }, [resetAll])

  useEffect(() => {
    let live = true
    api
      .get<Me>('/v1/me')
      .then((m) => {
        if (live) adopt(m)
      })
      .catch(() => undefined)
      .finally(() => live && setLoading(false))
    return () => {
      live = false
    }
  }, [adopt])

  // Another tab changed the session of this browser: start again rather than mix two workspaces.
  useEffect(
    () =>
      hearOtherTabs((workspaceId) => {
        if (current.current && current.current.workspaceId !== workspaceId)
          window.location.assign('/cases')
      }),
    [],
  )

  const change = useCallback(
    async (request: () => Promise<Me>) => {
      const m = await request()
      adopt(m)
      setNotice(null)
      tellOtherTabs(m.workspaceId)
      return m
    },
    [adopt],
  )
  const open = useCallback(
    (path: string, body: unknown) => change(() => api.post<Me>(path, body)),
    [change],
  )
  const signIn = useCallback((body: LoginBody) => open('/v1/auth/login', body), [open])
  const signInWithGoogle = useCallback((body: GoogleBody) => open('/v1/auth/google', body), [open])
  const enter = useCallback<SessionValue['enter']>((door, body) => open(DOORS[door], body), [open])

  // Fails closed: the local session is cleared even when the logout call fails.
  const signOut = useCallback(async () => {
    try {
      await api.post<void>('/v1/auth/logout')
    } finally {
      resetAll()
    }
  }, [resetAll])

  const value = useMemo(
    () => ({
      me,
      loading,
      sessionKey,
      notice,
      signIn,
      signInWithGoogle,
      enter,
      change,
      signOut,
      resetAll,
    }),
    [me, loading, sessionKey, notice, signIn, signInWithGoogle, enter, change, signOut, resetAll],
  )
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
}

export function useSession(): SessionValue {
  const value = useContext(SessionContext)
  if (!value) throw new Error('useSession needs a SessionProvider')
  return value
}
