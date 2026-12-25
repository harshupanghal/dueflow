import type { ChipKind } from '../../theme/tokens'

/** One made-up line of a list the product shows. */
export interface SampleRow {
  name: string
  detail: string
  kind: ChipKind
  status: string
  why: string
  figure: string
  bar?: [held: string, coming: string, short: string]
}

export interface Sample {
  id: string
  question: string
  answer: string
  figure: string
  why: string
  rows: SampleRow[]
}

/** Made-up companies and figures; the page labels them as sample data. */
export const SAMPLES: Sample[] = [
  {
    id: 'orders',
    question: 'Which orders are in trouble?',
    answer:
      'Every order that is late, short of material or short of machine hours, with the reason.',
    figure: 'Promised by',
    why: 'Why',
    rows: [
      row(
        'PO-4102',
        'Everest Hydraulics',
        'danger',
        'Needs attention',
        'Not fully dispatched, 7 days past the promised date',
        '18 Dec',
      ),
      row(
        'PO-4118',
        'Orbit Tractors',
        'danger',
        'Needs attention',
        'Bright bar 20 mm is short by 70',
        '6 Jan',
      ),
      row(
        'PO-4121',
        'Zenith Pumps',
        'warning',
        'Not certain',
        'No promised date is recorded',
        'Not recorded',
      ),
      row(
        'PO-4125',
        'Anand Packaging',
        'success',
        'Clear',
        'Nothing recorded so far is late or short',
        '14 Jan',
      ),
    ],
  },
  {
    id: 'payments',
    question: 'Who still owes us?',
    answer: 'What each buyer owes, counted only from invoice totals a person confirmed.',
    figure: 'Outstanding',
    why: 'Since the invoice',
    rows: [
      row('INV-217', 'Everest Hydraulics', 'neutral', 'Not paid yet', '168 days', '6,09,480.00'),
      row(
        'INV-227',
        'Vindhya Cement',
        'warning',
        'Part paid',
        '146 days, 2,09,625.00 received',
        '2,09,625.00',
      ),
      row('INV-239', 'Pinnacle Handling', 'neutral', 'Not paid yet', '135 days', '5,22,250.00'),
      row('INV-245', 'Metro Gears', 'success', 'Paid', 'Matched to a bank receipt', '0.00'),
    ],
  },
  {
    id: 'stock',
    question: 'Will material run out?',
    answer: 'What orders need against what is counted in stock and what suppliers still owe.',
    figure: 'Short',
    why: 'How the need is covered',
    rows: [
      {
        ...row('Bright bar 20 mm', '3 orders need it', 'danger', 'Short', '', '70 kg'),
        bar: ['180', '50', '70'],
      },
      {
        ...row('Oil seal 50', '2 orders need it', 'danger', 'Short', '', '150 nos'),
        bar: ['90', '60', '150'],
      },
      {
        ...row('Bearing 6205', '4 orders need it', 'info', 'Coming', '', '0'),
        bar: ['120', '160', '0'],
      },
      {
        ...row('Gasket set', '2 orders need it', 'success', 'In hand', '', '0'),
        bar: ['260', '0', '0'],
      },
    ],
  },
  {
    id: 'records',
    question: 'Which papers are about to end?',
    answer: 'Licences, certificates and supplier papers that are missing, expired or ending soon.',
    figure: 'Ends on',
    why: 'Newest copy',
    rows: [
      row(
        'Fire safety certificate',
        'Your company',
        'danger',
        'Expired',
        'fire-safety-2025.pdf',
        '19 Dec',
      ),
      row(
        'Factory licence',
        'Your company',
        'warning',
        'Ends in 18 days',
        'factory-licence.pdf',
        '12 Jan',
      ),
      row(
        'Material test certificate',
        'Deccan Steel',
        'danger',
        'No copy',
        'Nobody has added one',
        'Not known',
      ),
      row(
        'GST registration',
        'Your company',
        'success',
        'In order',
        'gst-registration.pdf',
        'No end date',
      ),
    ],
  },
]

function row(
  name: string,
  detail: string,
  kind: ChipKind,
  status: string,
  why: string,
  figure: string,
): SampleRow {
  return { name, detail, kind, status, why, figure }
}
