import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, mockApi } from '../test/mockApi'
import ResetPage from './ResetPage'

afterEach(() => vi.unstubAllGlobals())

const open = (url: string) =>
  render(
    <MemoryRouter initialEntries={[url]}>
      <ResetPage />
    </MemoryRouter>,
  )

describe('password reset', () => {
  it('asks for a link without saying whether the address exists', async () => {
    const { calls } = mockApi({ 'POST /v1/auth/password-reset': () => jsonResponse({}, 202) })
    open('/reset')
    await userEvent.type(screen.getByTestId('reset-email'), 'a@example.test')
    await userEvent.click(screen.getByTestId('reset-submit'))
    expect(await screen.findByTestId('reset-done')).toHaveTextContent('If that address')
    expect(String(calls[0]?.init.body)).toContain('a@example.test')
  })

  it('sends the token with the new password', async () => {
    const { calls } = mockApi({
      'POST /v1/auth/password-reset/confirm': () => jsonResponse({}),
    })
    open('/reset?token=t1')
    await userEvent.type(screen.getByTestId('reset-password'), 'a long new password')
    await userEvent.click(screen.getByTestId('reset-submit'))
    expect(await screen.findByTestId('reset-done')).toHaveTextContent('changed')
    expect(JSON.parse(String(calls[0]?.init.body))).toMatchObject({ token: 't1' })
  })
})
