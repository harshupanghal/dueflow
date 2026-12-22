import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { api, beginSession, setCsrfToken, setUnauthorizedHandler } from './client'
import type { GoogleBody, LoginBody, Me } from './types'

// Session state lives in memory only: nothing is written to browser storage, and the CSRF token is
// kept only in the client module. `sessionKey` changes on every reset so resource hooks drop data.
// Every sign-in, bootstrap and reset begins a new client session, so a late 401 from a request
// started earlier cannot end the session that replaced it.

export const SESSION_ENDED_NOTICE = 'Your session has ended. Sign in again.'

interface SessionValue {
  me: Me | null
  loading: boolean
  sessionKey: number
  notice: string | null
  signIn: (body: LoginBody) => Promise<void>
  signInWithGoogle: (body: GoogleBody) => Promise<void>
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

  const signIn = useCallback(
    async (body: LoginBody) => {
      const m = await api.post<Me>('/v1/auth/login', body)
      adopt(m)
      setNotice(null)
    },
    [adopt],
  )

  const signInWithGoogle = useCallback(
    async (body: GoogleBody) => {
      const m = await api.post<Me>('/v1/auth/google', body)
      adopt(m)
      setNotice(null)
    },
    [adopt],
  )

  // Fails closed: the local session is cleared even when the logout call fails.
  const signOut = useCallback(async () => {
    try {
      await api.post<void>('/v1/auth/logout')
    } finally {
      resetAll()
    }
  }, [resetAll])

  const value = useMemo(
    () => ({ me, loading, sessionKey, notice, signIn, signInWithGoogle, signOut, resetAll }),
    [me, loading, sessionKey, notice, signIn, signInWithGoogle, signOut, resetAll],
  )
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
}

export function useSession(): SessionValue {
  const value = useContext(SessionContext)
  if (!value) throw new Error('useSession needs a SessionProvider')
  return value
}
