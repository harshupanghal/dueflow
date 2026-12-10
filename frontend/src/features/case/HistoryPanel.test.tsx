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

  it('says so when there is nothing yet', () => {
    render(<HistoryPanel events={[]} />)
    expect(screen.getByTestId('history-panel')).toHaveTextContent('Nothing has happened')
  })
})
