import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { CaseSummary } from '../../api/types'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import { BuyerEmailForm } from './BuyerEmailForm'
import { LifecyclePanel } from './LifecyclePanel'

afterEach(() => vi.unstubAllGlobals())

function show(over: Partial<CaseSummary>) {
  const onChanged = vi.fn()
  const onDeleted = vi.fn()
  const caseData: CaseSummary = {
    caseId: 'c1',
    caseNumber: 'C-0001',
    buyerId: 'b1',
    poReference: 'PO-100',
    state: 'sent',
    contentVersion: 2,
    version: 7,
    allowedActions: [],
    ...over,
  }
  render(<LifecyclePanel caseData={caseData} onChanged={onChanged} onDeleted={onDeleted} />)
  return { onChanged, onDeleted }
}

describe('lifecycle panel', () => {
  it('offers only what the backend allows', () => {
    show({ allowedActions: ['request-acceptance'], acceptanceRequested: true })
    expect(screen.queryByTestId('action-request-acceptance')).not.toBeInTheDocument()
    expect(screen.queryByTestId('action-accept')).not.toBeInTheDocument()
    expect(screen.queryByTestId('action-delete')).not.toBeInTheDocument()
  })

  it('asks before acting and sends the case version', async () => {
    const { calls } = mockApi({
      'POST /v1/cases/c1/actions/close': () => jsonResponse({}),
    })
    const { onChanged } = show({ allowedActions: ['close'] })
    await userEvent.click(screen.getByTestId('action-close'))
    expect(calls).toHaveLength(0)
    await userEvent.click(screen.getByRole('button', { name: 'Close case' }))
    await waitFor(() => expect(onChanged).toHaveBeenCalled())
    expect(calls[0].init.body).toBe('{"caseVersion":7}')
  })

  it('reloads the case and keeps the dialog open when refused', async () => {
    mockApi({
      'POST /v1/cases/c1/actions/accept': () => errorResponse(409, 'conflict', 'It changed.'),
    })
    const { onChanged } = show({ allowedActions: ['accept'] })
    await userEvent.click(screen.getByTestId('action-accept'))
    await userEvent.click(screen.getByRole('button', { name: 'Mark accepted' }))
    expect(await screen.findByText('It changed.')).toBeInTheDocument()
    expect(onChanged).toHaveBeenCalled()
  })

  it('deletes only after the case number is typed', async () => {
    const { calls } = mockApi({ 'DELETE /v1/cases/c1': () => jsonResponse({}, 202) })
    const { onDeleted } = show({ allowedActions: ['delete'] })
    await userEvent.click(screen.getByTestId('action-delete'))
    expect(screen.getByTestId('delete-confirm')).toBeDisabled()
    await userEvent.type(screen.getByTestId('delete-confirm-number'), 'C-0001')
    await userEvent.click(screen.getByTestId('delete-confirm'))
    await waitFor(() => expect(onDeleted).toHaveBeenCalled())
    expect(calls[0].init.body).toBe('{"confirmCaseNumber":"C-0001"}')
  })
})

describe('buyer email form', () => {
  it('sends the pasted text once and clears it', async () => {
    const { calls } = mockApi({
      'POST /v1/cases/c1/buyer-email': () => jsonResponse({ documentId: 'd1' }, 201),
    })
    const onDone = vi.fn()
    render(<BuyerEmailForm caseId="c1" onDone={onDone} />)
    await userEvent.click(screen.getByTestId('buyer-email-open'))
    expect(screen.getByTestId('buyer-email-add')).toBeDisabled()
    await userEvent.type(screen.getByTestId('buyer-email-text'), 'We paid half.')
    await userEvent.click(screen.getByTestId('buyer-email-add'))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(calls[0].init.body).toBe('{"text":"We paid half."}')
    expect(screen.getByTestId('buyer-email-text')).toHaveValue('')
  })
})
