import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import JoinPage from '../../pages/JoinPage'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import { TeamPanel } from './TeamPanel'

afterEach(() => vi.unstubAllGlobals())

const team = {
  users: [{ userId: 'u2', email: 'exec@a.test', role: 'accounts-executive' }],
  invites: [],
}

describe('team panel', () => {
  it('invites with the chosen role and removes only after confirming', async () => {
    const { calls } = mockApi({
      'GET /v1/users': () => jsonResponse(team),
      'POST /v1/invites': () => jsonResponse({ inviteId: 'i1' }, 201),
      'DELETE /v1/users/u2': () => new Response(null, { status: 204 }),
    })
    render(<TeamPanel />)
    await userEvent.click(await screen.findByTestId('invite-open'))
    await userEvent.type(await screen.findByTestId('invite-email'), 'new@a.test')
    await userEvent.click(screen.getByTestId('invite-send'))
    // the panel says it was sent and stays open for another invite, until the person closes it
    expect(await screen.findByText('Invitation created for new@a.test.')).toBeVisible()
    await userEvent.click(screen.getByRole('button', { name: 'Close' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Remove' }))
    expect(calls.some((c) => c.init.method === 'DELETE')).toBe(false)
    await userEvent.click(screen.getByRole('button', { name: 'Remove' }))
    await waitFor(() => expect(calls.some((c) => c.init.method === 'DELETE')).toBe(true))
    const invited = calls.find((c) => c.init.method === 'POST')!
    expect(invited.init.body).toBe('{"email":"new@a.test","role":"accounts-executive"}')
  })

  it('shows the refusal to someone who may not manage users', async () => {
    mockApi({ 'GET /v1/users': () => errorResponse(403, 'forbidden', 'Not allowed.') })
    render(<TeamPanel />)
    expect(await screen.findByText('You do not have permission to do that.')).toBeInTheDocument()
  })
})

describe('join page', () => {
  it('sends the token with the new password', async () => {
    const { calls } = mockApi({
      'POST /v1/invites/accept': () => jsonResponse({ email: 'new@a.test' }),
    })
    render(
      <MemoryRouter initialEntries={['/join?token=abc']}>
        <JoinPage />
      </MemoryRouter>,
    )
    await userEvent.type(screen.getByTestId('join-password'), 'x'.repeat(12))
    await userEvent.click(screen.getByRole('button', { name: 'Join' }))
    expect(await screen.findByTestId('join-done')).toHaveTextContent('new@a.test')
    expect(calls[0].init.body).toBe(`{"token":"abc","password":"${'x'.repeat(12)}"}`)
  })
})
