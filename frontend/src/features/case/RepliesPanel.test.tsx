import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../api/client'
import type { CaseSummary } from '../../api/types'
import { RepliesPanel } from './RepliesPanel'

const caseData = { caseId: 'c1' } as CaseSummary
const proposed = {
  replyId: 'r1',
  text: 'Please correct the invoice.',
  classification: 'correction-request',
  classificationStatus: 'proposed',
  receivedAt: '2026-12-10T09:00:00Z',
}

describe('replies panel', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('labels a suggestion and saves it only when a person confirms', async () => {
    vi.spyOn(api, 'get').mockResolvedValue({ items: [proposed] })
    const put = vi.spyOn(api, 'put').mockResolvedValue({})
    const onChanged = vi.fn()
    render(<RepliesPanel caseData={caseData} onChanged={onChanged} />)
    expect(await screen.findByTestId('reply')).toHaveTextContent('Suggested by AI')
    expect(put).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Confirm' }))
    await waitFor(() => expect(onChanged).toHaveBeenCalled())
    expect(put).toHaveBeenCalledWith('/v1/replies/r1/classification', {
      classification: 'correction-request',
    })
  })

  it('keeps the pasted text and shows the error when adding fails', async () => {
    vi.spyOn(api, 'get').mockResolvedValue({ items: [] })
    vi.spyOn(api, 'post').mockRejectedValue(new Error('Try again in a moment.'))
    render(<RepliesPanel caseData={caseData} onChanged={vi.fn()} />)
    const box = screen.getByLabelText("Paste the buyer's reply")
    fireEvent.change(box, { target: { value: 'We object.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Add reply' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Try again')
    expect(box).toHaveValue('We object.')
  })
})
