import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import type { VendorDetail } from './types'

export function useVendor(vendorId: string) {
  const { state, data, error, reload } = useResource(
    () => api.get<VendorDetail>(`/v1/procurement/vendors/${vendorId}`),
    [vendorId],
  )
  // A supplier whose quotations were all removed is still a page to show, not an empty list.
  return { state: state === 'empty' ? ('ready' as const) : state, vendor: data, error, reload }
}
