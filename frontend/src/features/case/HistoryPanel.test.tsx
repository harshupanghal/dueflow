import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { HistoryPanel } from './HistoryPanel'

describe('history panel', () => {
  it('lists the recorded events in the order given', () => {
    render(
      <HistoryPanel
        events={[
          { eventId: '1', time: '2026-12-10T09:00:00Z', kind: 'case-created' },
          {
            eventId: '2',
            time: '2026-12-10T10:00:00Z',
            kind: 'approved',
            summary: 'Approval a1 approved',
          },
        ]}
      />,
    )
    const rows = screen.getAllByTestId('history-event')
    expect(rows[0]).toHaveTextContent('case created')
    expect(rows[1]).toHaveTextContent('Approval a1 approved')
  })

  it('shows field names and hides internal ids', () => {
    const at = '2026-12-10T10:00:00Z'
    const summaries = [
      'invoice.line.L1.taxAmount confirm',
      'po.poReference correct',
      'Check run ed6739dc-8c5d-4d90-be29-69d8846df180',
      'Approval b824e025-43b0-466c-b556-7e477c0ddf22 approved',
    ]
    render(
      <HistoryPanel
        events={summaries.map((summary, i) => ({
          eventId: String(i),
          time: at,
          kind: 'value-confirmed',
          summary,
        }))}
      />,
    )
    const rows = screen.getAllByTestId('history-event')
    expect(rows[0]).toHaveTextContent('Invoice line L1 tax amount confirmed')
    expect(rows[1]).toHaveTextContent('PO PO reference corrected')
    expect(rows[2]).toHaveTextContent(/^Checks run/)
    expect(rows[3]).toHaveTextContent(/^Approval approved/)
  })

  it('says so when there is nothing yet', () => {
    render(<HistoryPanel events={[]} />)
    expect(screen.getByTestId('history-panel')).toHaveTextContent('Nothing has happened')
  })
})
