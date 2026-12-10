import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from '../../api/client'
import type { CaseSummary } from '../../api/types'
import type { AuditItem } from './AuditTable'

interface Page {
  items: AuditItem[]
  nextCursor: string | null
}

/** The workspace's audit entries, newest first, with case numbers for the links. */
export function useAuditLog() {
  const [items, setItems] = useState<AuditItem[]>([])
  const [nextCursor, setNextCursor] = useState<string | null>(null)
  const [caseNumbers, setCaseNumbers] = useState<Record<string, string>>({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback((cursor: string | null) => {
    const query = cursor ? `?cursor=${encodeURIComponent(cursor)}` : ''
    api
      .get<Page>(`/v1/audit-log${query}`)
      .then((page) => {
        setItems((old) => (cursor ? [...old, ...page.items] : page.items))
        setNextCursor(page.nextCursor)
      })
      .catch((e) => setError(errorText(e)))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    load(null)
    api
      .get<{ items: CaseSummary[] }>('/v1/cases')
      .then((d) => setCaseNumbers(Object.fromEntries(d.items.map((c) => [c.caseId, c.caseNumber]))))
      .catch(() => setCaseNumbers({})) // the table still links each case without its number
  }, [load])

  return { items, caseNumbers, nextCursor, loading, error, loadMore: () => load(nextCursor) }
}
