import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '../../api/client'
import type { CaseException } from '../../api/types'
import { ExceptionResolution } from './ExceptionResolution'

const open: CaseException = { exceptionId: 'e1', statements: [], status: 'open' }
const resolved: CaseException = {
  ...open,
  status: 'resolved',
  resolutionOutcome: 'invoice-corrected',
  resolutionNote: 'Credit note CN-12 issued.',
}

describe('exception resolution', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('records an outcome and a note, then reports the change', async () => {
    const put = vi.spyOn(api, 'put').mockResolvedValue({})
    const onChanged = vi.fn()
    render(<ExceptionResolution exception={open} canResolve onChanged={onChanged} />)
    const user = userEvent.setup()
    await user.click(screen.getByTestId('resolve-open'))
    expect(screen.getByTestId('resolve-save')).toBeDisabled() // an outcome is required
    await user.click(screen.getByLabelText('Invoice corrected'))
    await user.click(screen.getByTestId('resolve-note'))
    await user.paste('Credit note CN-12 issued.') // pasted: typing key by key is slow under load
    await user.click(screen.getByTestId('resolve-save'))
    await waitFor(() => expect(onChanged).toHaveBeenCalled())
    expect(put).toHaveBeenCalledWith('/v1/exceptions/e1/resolution', {
      outcome: 'invoice-corrected',
      note: 'Credit note CN-12 issued.',
    })
  })

  it('leaves out an empty note', async () => {
    const put = vi.spyOn(api, 'put').mockResolvedValue({})
    render(<ExceptionResolution exception={open} canResolve onChanged={vi.fn()} />)
    const user = userEvent.setup()
    await user.click(screen.getByTestId('resolve-open'))
    await user.click(screen.getByLabelText('Not an issue'))
    await user.click(screen.getByTestId('resolve-save'))
    await waitFor(() =>
      expect(put).toHaveBeenCalledWith('/v1/exceptions/e1/resolution', { outcome: 'not-an-issue' }),
    )
  })

  it('keeps the form and shows why when saving is refused', async () => {
    vi.spyOn(api, 'put').mockRejectedValue(
      new ApiError(409, 'transition_refused', "That is not allowed in the case's current state."),
    )
    const onChanged = vi.fn()
    render(<ExceptionResolution exception={open} canResolve onChanged={onChanged} />)
    const user = userEvent.setup()
    await user.click(screen.getByTestId('resolve-open'))
    await user.click(screen.getByLabelText('Buyer accepted it'))
    await user.click(screen.getByTestId('resolve-save'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent('not allowed')
    expect(screen.getByTestId('resolve-form')).toBeInTheDocument()
    expect(onChanged).not.toHaveBeenCalled()
  })

  it('shows how a resolved exception ended and can reopen it', async () => {
    const del = vi.spyOn(api, 'del').mockResolvedValue({})
    const onChanged = vi.fn()
    render(<ExceptionResolution exception={resolved} canResolve onChanged={onChanged} />)
    expect(screen.getByTestId('exception-resolved')).toHaveTextContent(
      'Resolved: Invoice corrected',
    )
    expect(screen.getByText('Note: Credit note CN-12 issued.')).toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole('button', { name: 'Reopen' }))
    await waitFor(() => expect(onChanged).toHaveBeenCalled())
    expect(del).toHaveBeenCalledWith('/v1/exceptions/e1/resolution')
  })

  it('offers nothing to change when the case does not allow it', () => {
    const { rerender } = render(
      <ExceptionResolution exception={open} canResolve={false} onChanged={vi.fn()} />,
    )
    expect(screen.queryByTestId('resolve-open')).not.toBeInTheDocument()
    rerender(<ExceptionResolution exception={resolved} canResolve={false} onChanged={vi.fn()} />)
    expect(screen.getByTestId('exception-resolved')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Reopen' })).not.toBeInTheDocument()
  })
})
