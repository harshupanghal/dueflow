/** One way three papers can disagree. `null` is a figure that paper does not carry. */
export interface PaperCase {
  id: string
  name: string
  papers: { title: string; figures: (string | null)[]; differs?: boolean }[]
  /** The row where the check stops. */
  row: number
  finding: string
  question: string
}

export const ROWS = ['Item', 'Quantity', 'Rate', 'Total']

export const CASES: PaperCase[] = [
  {
    id: 'quantity',
    name: 'Quantity',
    papers: [
      { title: 'Purchase order', figures: ['Gear 32T', '100', '450.00', '45,000.00'] },
      { title: 'Delivery challan', figures: ['Gear 32T', '100', null, null] },
      { title: 'Invoice', figures: ['Gear 32T', '120', '450.00', '54,000.00'], differs: true },
    ],
    row: 1,
    finding: 'The invoice bills 20 more than was ordered.',
    question:
      'Your order shows 100 pieces and our invoice shows 120. Which quantity should we bill?',
  },
  {
    id: 'rate',
    name: 'Rate',
    papers: [
      { title: 'Purchase order', figures: ['Gear 32T', '100', '450.00', '45,000.00'] },
      { title: 'Delivery challan', figures: ['Gear 32T', '100', null, null] },
      { title: 'Invoice', figures: ['Gear 32T', '100', '475.00', '47,500.00'], differs: true },
    ],
    row: 2,
    finding: 'The invoice rate is 25.00 above the order.',
    question: 'Your order shows a rate of 450.00 and our invoice 475.00. Which rate is agreed?',
  },
  {
    id: 'delivery',
    name: 'Delivery',
    papers: [
      { title: 'Purchase order', figures: ['Gear 32T', '100', '450.00', '45,000.00'] },
      { title: 'Delivery challan', figures: ['Gear 32T', '80', null, null], differs: true },
      { title: 'Invoice', figures: ['Gear 32T', '100', '450.00', '45,000.00'] },
    ],
    row: 1,
    finding: '80 were delivered, but 100 are billed.',
    question:
      'Our challan shows 80 pieces delivered and the invoice bills 100. What did you receive?',
  },
]
