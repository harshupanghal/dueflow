import type { IconName } from '../../components/Icon'
import type { ChipKind } from '../../theme/tokens'

export interface StageRow {
  icon?: IconName
  name: string
  detail: string
  kind: ChipKind
  status: string
}

export interface Stage {
  title: string
  text: string
  rows?: StageRow[]
  /** The last step ends in words, not in a list. */
  message?: string[]
}

const file = (name: string, detail: string): StageRow => ({
  icon: 'file',
  name,
  detail,
  kind: 'success',
  status: 'Added',
})
const value = (detail: string, name: string): StageRow => ({
  name,
  detail,
  kind: 'success',
  status: 'Confirmed',
})
const check = (name: string, detail: string, agrees = true): StageRow => ({
  name,
  detail,
  kind: agrees ? 'success' : 'danger',
  status: agrees ? 'Agrees' : 'Differs',
})

/** A real sequence: each step needs the one before it. */
export const STAGES: Stage[] = [
  {
    title: 'Add the papers',
    text: 'Purchase order, invoice, delivery challan, goods receipt and the buyer’s email. PDFs or photos from a phone.',
    rows: [
      file('Purchase order.pdf', '2 pages'),
      file('Invoice.pdf', '1 page'),
      file('Delivery challan.jpg', 'Photo'),
      file('Buyer’s email', 'Pasted text'),
    ],
  },
  {
    title: 'Confirm what was read',
    text: 'Quantities, rates and dates are read for you, each with the page it came from. None counts until a person confirms it.',
    rows: [
      value('Quantity on the order, page 1', '100'),
      value('Quantity on the invoice, page 1', '120'),
      value('Rate on the invoice, page 1', '450.00'),
      value('Quantity on the challan, page 1', '100'),
    ],
  },
  {
    title: 'See where they disagree',
    text: 'Fixed rules compare quantities, rates, totals and dates. The same papers always give the same answer.',
    rows: [
      check('Rate', 'Invoice 450.00, order 450.00'),
      check('Quantity', 'Invoice 120, order 100', false),
      check('Delivery', 'Challan 100, order 100'),
      check('Order reference', 'The same on both papers'),
    ],
  },
  {
    title: 'Ask the buyer',
    text: 'The question is drafted from what disagreed and quotes the page. The Owner reads it, changes it and approves it.',
    message: [
      'Your purchase order, page 1, shows 100 pieces.',
      'Our invoice, page 1, shows 120.',
      'Please tell us which quantity is right, so that we can correct the invoice or ask you to amend the order.',
    ],
  },
]
