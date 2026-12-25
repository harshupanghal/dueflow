import { useState } from 'react'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import type { Purchase } from './types'

/** One purchase. Every change answers with the whole purchase, so the newer copy replaces the
 *  loaded one without a second request. */
export function usePurchase(purchaseId: string) {
  const { state, data, error, reload } = useResource(
    () => api.get<Purchase>(`/v1/procurement/purchases/${purchaseId}`),
    [purchaseId],
  )
  const [changed, setPurchase] = useState<Purchase | null>(null)
  const purchase = data && changed?.purchaseId === purchaseId ? changed : data
  // A purchase with no lines yet is still a page to show, not an empty list.
  return {
    state: state === 'empty' ? ('ready' as const) : state,
    purchase,
    error,
    reload,
    setPurchase,
  }
}
