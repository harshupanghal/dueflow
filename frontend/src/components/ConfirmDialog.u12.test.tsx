import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import { errorResponse, mockApi } from '../test/mockApi'
import { ConfirmDialog } from './ConfirmDialog'

afterEach(() => vi.unstubAllGlobals())

function Harness({ onConfirm }: { onConfirm: () => Promise<unknown> | void }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>
        Approve case
      </button>
      <ConfirmDialog
        open={open}
        title="Approve and send?"
        effect="The message is sent to the buyer."
        confirmLabel="Approve"
        onConfirm={onConfirm}
        onClose={() => setOpen(false)}
      />
    </>
  )
}

async function openDialog(onConfirm: () => Promise<unknown> | void = () => undefined) {
  const user = userEvent.setup()
  render(<Harness onConfirm={onConfirm} />)
  await user.click(screen.getByRole('button', { name: 'Approve case' }))
  const dialog = await screen.findByRole('dialog', { name: 'Approve and send?' })
  return { user, dialog }
}

describe('ConfirmDialog', () => {
  it('opens with a labelled title and the effect, and moves focus inside', async () => {
    const { dialog } = await openDialog()
    expect(dialog).toHaveAccessibleDescription('The message is sent to the buyer.')
    await waitFor(() => expect(dialog.contains(document.activeElement)).toBe(true))
  })

  it('keeps focus inside while Tab cycles', async () => {
    const { user, dialog } = await openDialog()
    for (let i = 0; i < 5; i++) {
      await user.tab()
      expect(dialog.contains(document.activeElement)).toBe(true)
    }
  })

  it('closes on Escape and returns focus to the opening button', async () => {
    const { user } = await openDialog()
    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.getByRole('button', { name: 'Approve case' })).toHaveFocus()
  })

  it('closes on Cancel and returns focus to the opening button', async () => {
    const { user } = await openDialog()
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(screen.getByRole('button', { name: 'Approve case' })).toHaveFocus()
  })

  it('disables both buttons while the action runs, then closes', async () => {
    let finish: () => void = () => undefined
    const { user } = await openDialog(() => new Promise<void>((resolve) => (finish = resolve)))
    await user.click(screen.getByRole('button', { name: 'Approve' }))
    expect(screen.getByRole('button', { name: 'Approve' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeDisabled()
    await user.keyboard('{Escape}')
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    finish()
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('stays open with the plain message when the action fails', async () => {
    mockApi({
      'POST /v1/approve': () =>
        errorResponse(500, 'error', 'Traceback (most recent call last): secret.py line 9'),
    })
    const { user } = await openDialog(() => api.post('/v1/approve'))
    await user.click(screen.getByRole('button', { name: 'Approve' }))
    const message = await screen.findByTestId('error-message')
    expect(message).toHaveTextContent('Something went wrong on our side. Try again in a moment.')
    expect(screen.getByRole('dialog')).not.toHaveTextContent('Traceback')
    expect(screen.getByRole('button', { name: 'Approve' })).toBeEnabled()
  })
})
