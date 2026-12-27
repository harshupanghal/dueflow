import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from '../../api/client'
import { useAction } from '../../api/useAction'
import type { PaymentStatementDetail, PaymentTransaction, SplitPart } from './types'

/** One statement's transactions, with a way to resolve (assign, split or clear) a transaction's
 *  match in place, without reloading the whole statement. */
export function usePaymentStatement(statementId: string) {
  const [detail, setDetail] = useState<PaymentStatementDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const resolveAction = useAction()

  const path = `/v1/payments/statements/${statementId}`
  const load = useCallback(() => {
    setLoading(true)
    api
      .get<PaymentStatementDetail>(path)
      .then(setDetail)
      .catch((e) => setError(errorText(e)))
      .finally(() => setLoading(false))
  }, [path])

  useEffect(() => load(), [load])

  const change = (transactionId: string, what: 'match' | 'allocations', body: unknown) =>
    resolveAction.run(async () => {
      const updated = await api.put<PaymentTransaction>(
        `/v1/payments/transactions/${transactionId}/${what}`,
        body,
      )
      setDetail((old) =>
        old
          ? {
              ...old,
              transactions: old.transactions.map((t) =>
                t.transactionId === transactionId ? updated : t,
              ),
            }
          : old,
      )
      return updated
    })

  const resolve = (transactionId: string, caseId: string | null) =>
    change(transactionId, 'match', { caseId })
  const split = (transactionId: string, allocations: SplitPart[]) =>
    change(transactionId, 'allocations', { allocations })

  const recheck = () =>
    resolveAction.run(async () =>
      setDetail(await api.post<PaymentStatementDetail>(`${path}/recheck`)),
    )

  return {
    detail,
    recheck,
    loading,
    error,
    resolve,
    split,
    resolving: resolveAction.busy,
    resolveError: resolveAction.error,
  }
}
