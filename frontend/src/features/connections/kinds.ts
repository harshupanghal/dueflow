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
  tally: {
    name: 'Tally',
    brings:
      'Stock and sales orders, sent by a small program on the computer where Tally runs. DueFlow never connects to that computer.',
  },
  mailbox: {
    name: 'Mailbox',
    brings:
      'In a case, the emails your saved contacts of that buyer sent. DueFlow looks for no others, changes nothing in the mailbox and stores nothing until you add it.',
    fields: [
      { name: 'address', label: 'Email address' },
      { name: 'host', label: 'IMAP server', hint: 'For example imap.gmail.com or imap.zoho.in.' },
      { name: 'password', label: 'App password', secret: true },
    ],
    help: 'Make an app password in the security settings of your mail provider and use it here, never your own password. Outlook.com and Microsoft 365 no longer allow this way in: save those emails as files instead.',
  },
}
