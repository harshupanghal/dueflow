import { useState } from 'react'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import type { SalesOrder } from './types'

/** One customer order. Every change answers with the whole order, so the newer copy replaces the
 *  loaded one without a second request. */
export function useOrder(orderId: string) {
  const { state, data, error, reload } = useResource(
    () => api.get<SalesOrder>(`/v1/orders/${orderId}`),
    [orderId],
  )
  const [changed, setOrder] = useState<SalesOrder | null>(null)
  const order = data && changed?.salesOrderId === orderId ? changed : data
  return { state, order, error, reload, setOrder }
}
