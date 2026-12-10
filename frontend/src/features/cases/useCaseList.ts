import { useCallback, useEffect, useRef, useState } from 'react'
import { api, errorText } from '../../api/client'
import type { CaseSummary } from '../../api/types'

export interface CaseFilters {
  q: string
  state: string
  buyerId: string
}

interface CasePageData {
  items: CaseSummary[]
  nextCursor?: string | null
}

function query(filters: CaseFilters, cursor?: string | null): string {
  const params = new URLSearchParams()
  if (filters.q.trim()) params.set('q', filters.q.trim())
  if (filters.state) params.set('state', filters.state)
  if (filters.buyerId) params.set('buyerId', filters.buyerId)
  if (cursor) params.set('cursor', cursor)
  const text = params.toString()
  return text ? `?${text}` : ''
}

/** One page at a time; an older, slower answer never replaces a newer one. */
export function useCaseList(filters: CaseFilters) {
  const [cases, setCases] = useState<CaseSummary[] | null>(null)
  const [cursor, setCursor] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const latest = useRef(0)

  const load = useCallback(
    async (from: string | null) => {
      const mine = ++latest.current
      try {
        const page = await api.get<CasePageData>(`/v1/cases${query(filters, from)}`)
        if (mine !== latest.current) return
        setCases((old) => (from && old ? [...old, ...page.items] : page.items))
        setCursor(page.nextCursor ?? null)
        setError(null)
      } catch (e) {
        if (mine === latest.current) setError(errorText(e))
      }
    },
    [filters],
  )

  useEffect(() => {
    void load(null)
  }, [load])

  return { cases, error, hasMore: cursor !== null, loadMore: () => load(cursor) }
}
