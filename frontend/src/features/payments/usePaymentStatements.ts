import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from '../../api/client'
import type { PaymentStatement } from './types'

/** The workspace's uploaded bank statements, newest first, with reconciliation counts. */
export function usePaymentStatements() {
  const [items, setItems] = useState<PaymentStatement[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(() => {
    setLoading(true)
    api
      .get<{ items: PaymentStatement[] }>('/v1/payments/statements')
      .then((page) => setItems(page.items))
      .catch((e) => setError(errorText(e)))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => load(), [load])

  return { items, loading, error, reload: load }
}
