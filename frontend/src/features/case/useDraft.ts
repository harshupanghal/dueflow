import { useCallback, useEffect, useState } from 'react'
import { api } from '../../api/client'
import type { Buyer, CaseSummary, Draft } from '../../api/types'

/** The latest draft of the case, its editable text and the buyer's saved contacts. */
export function useDraft(caseData: CaseSummary) {
  const [draft, setDraft] = useState<Draft | null>(null)
  const [subject, setSubject] = useState('')
  const [body, setBody] = useState('')
  const [contacts, setContacts] = useState<Buyer['contacts']>([])

  const load = useCallback(async () => {
    const data = await api.get<{ items: Draft[] }>(`/v1/cases/${caseData.caseId}/drafts`)
    const latest = data.items[data.items.length - 1] ?? null
    setDraft(latest)
    if (latest) {
      setSubject(latest.subject)
      setBody(latest.body)
    }
  }, [caseData.caseId])

  useEffect(() => {
    load().catch(() => setDraft(null))
  }, [load, caseData.state])

  useEffect(() => {
    api
      .get<{ items: Buyer[] }>('/v1/buyers')
      .then((d) => setContacts(d.items.find((b) => b.buyerId === caseData.buyerId)?.contacts ?? []))
      .catch(() => setContacts([]))
  }, [caseData.buyerId])

  return { draft, subject, setSubject, body, setBody, contacts: contacts ?? [], load }
}
