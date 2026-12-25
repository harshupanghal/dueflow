import { useState } from 'react'
import { api } from '../../api/client'
import { usePagedResource } from '../../api/useResource'
import type { AuditPageBody } from './words'

export interface Narrowed {
  area: string
  actorId: string
}

/** The workspace's history, newest first, and the people it names. */
export function useAuditLog() {
  const [narrowed, setNarrowed] = useState<Narrowed>({ area: '', actorId: '' })
  const [people, setPeople] = useState<AuditPageBody['people']>([])
  const log = usePagedResource(
    async (cursor) => {
      const asked = Object.entries({ ...narrowed, cursor: cursor ?? '' }).filter(([, v]) => v)
      const query = asked.length > 0 ? `?${new URLSearchParams(asked)}` : ''
      const page = await api.get<AuditPageBody>(`/v1/audit-log${query}`)
      setPeople(page.people)
      return { items: page.items, nextCursor: page.nextCursor ?? null }
    },
    [narrowed],
  )
  return { ...log, people, narrowed, narrow: setNarrowed }
}
