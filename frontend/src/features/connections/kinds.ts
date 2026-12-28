import type { ConnectionKind } from '../../api/useConnections'

/** What each outside account is called and what it can bring in. */
export const KINDS: Record<ConnectionKind, { name: string; brings: string }> = {
  zoho: {
    name: 'Zoho Books',
    brings: 'Sales orders, stock on hand, customers, vendors and invoices. DueFlow only reads.',
  },
}
