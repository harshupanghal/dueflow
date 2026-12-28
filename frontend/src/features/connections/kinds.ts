import type { ConnectionKind } from '../../api/useConnections'

export interface KeyField {
  name: string
  label: string
  hint?: string
  /** Not shown while it is typed. */
  secret?: boolean
}

interface Kind {
  name: string
  brings: string
  /** What an Owner types to connect it; without fields the account has a sign-in page of its own. */
  fields?: KeyField[]
  /** Where the keys come from, and what they should be allowed to do. */
  help?: string
}

/** What each outside account is called, what it can bring in and what it needs. */
export const KINDS: Record<ConnectionKind, Kind> = {
  zoho: {
    name: 'Zoho Books',
    brings:
      'Sales orders, stock on hand, customers, vendors, invoices and payments received. DueFlow only reads.',
  },
  razorpay: {
    name: 'Razorpay',
    brings: 'Payments your buyers made and refunds, month by month. DueFlow only reads.',
    fields: [
      { name: 'keyId', label: 'Key id', hint: 'It starts with rzp_live_ or rzp_test_.' },
      { name: 'keySecret', label: 'Key secret', secret: true },
    ],
    help: 'In the Razorpay dashboard: Account and settings, API keys, Generate key.',
  },
  'gst-check': {
    name: 'GST number check',
    brings:
      'Says whether a GST number is in use and whose it is, through your own Cashfree account. Only the number is sent.',
    fields: [
      { name: 'clientId', label: 'Client id' },
      { name: 'clientSecret', label: 'Client secret', secret: true },
    ],
    help: 'In the Cashfree dashboard: Secure ID, Developers, API keys. Allow the address of this server there. Cashfree charges your account for each check, so these keys are first tried with your first check.',
  },
}
