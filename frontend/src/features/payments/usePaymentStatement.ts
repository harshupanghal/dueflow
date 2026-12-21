import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from '../../api/client'
import { useAction } from '../../api/useAction'
import type { PaymentStatementDetail, PaymentTransaction } from './types'

/** One statement's transactions, with a way to resolve (assign/reassign/clear) a transaction's
 *  match in place, without reloading the whole statement. */
export function usePaymentStatement(statementId: string) {
  const [detail, setDetail] = useState<PaymentStatementDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const resolveAction = useAction()

  const load = useCallback(() => {
    setLoading(true)
    api
      .get<PaymentStatementDetail>(`/v1/payments/statements/${statementId}`)
      .then(setDetail)
      .catch((e) => setError(errorText(e)))
      .finally(() => setLoading(false))
  }, [statementId])

  useEffect(() => load(), [load])

  const resolve = (transactionId: string, caseId: string | null) =>
    resolveAction.run(async () => {
      const updated = await api.put<PaymentTransaction>(
        `/v1/payments/transactions/${transactionId}/match`,
        { caseId },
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

  return {
    detail,
    loading,
    error,
    resolve,
    resolving: resolveAction.busy,
    resolveError: resolveAction.error,
  }
}
