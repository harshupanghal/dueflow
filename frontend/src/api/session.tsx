import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { api, setCsrfToken } from './client'
import type { LoginBody, Me } from './types'

interface SessionValue {
  me: Me | null
  loading: boolean
  signIn: (body: LoginBody) => Promise<void>
  signOut: () => Promise<void>
}

const SessionContext = createContext<SessionValue | null>(null)

export function SessionProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let live = true
    api
      .get<Me>('/v1/me')
      .then((m) => {
        if (!live) return
        setCsrfToken(m.csrfToken ?? null)
        setMe(m)
      })
      .catch(() => undefined)
      .finally(() => live && setLoading(false))
    return () => {
      live = false
    }
  }, [])

  const signIn = useCallback(async (body: LoginBody) => {
    const m = await api.post<Me>('/v1/auth/login', body)
    setCsrfToken(m.csrfToken ?? null)
    setMe(m)
  }, [])

  const signOut = useCallback(async () => {
    await api.post<void>('/v1/auth/logout')
    setCsrfToken(null)
    setMe(null)
  }, [])

  const value = useMemo(() => ({ me, loading, signIn, signOut }), [me, loading, signIn, signOut])
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
}

export function useSession(): SessionValue {
  const value = useContext(SessionContext)
  if (!value) throw new Error('useSession needs a SessionProvider')
  return value
}
