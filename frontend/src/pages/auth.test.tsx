import { StrictMode } from 'react'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SessionProvider } from '../api/session'
import { errorResponse, mockApi } from '../test/mockApi'
import LoginPage from './LoginPage'
import SignupPage from './SignupPage'
import VerifyPage from './VerifyPage'

afterEach(() => vi.unstubAllGlobals())

const wrap = (ui: React.ReactNode, path = '/') =>
  render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider>{ui}</SessionProvider>
    </MemoryRouter>,
  )

describe('login', () => {
  it('disables the button while the request runs and keeps what was typed on failure', async () => {
    let release: (r: Response) => void = () => undefined
    mockApi({
      'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no'),
      'POST /v1/auth/login': () => new Promise<Response>((resolve) => (release = resolve)),
    })
    wrap(<LoginPage />)
    const user = userEvent.setup()
    await user.type(screen.getByTestId('login-email'), 'a@b.test')
    await user.type(screen.getByTestId('login-password'), 'secret-pass')
    await user.click(screen.getByTestId('login-submit'))
    expect(screen.getByTestId('login-submit')).toBeDisabled()
    release(errorResponse(401, 'unauthenticated', 'The email or password is not correct.'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent(
      'The email or password is not correct.',
    )
    expect(screen.getByTestId('login-submit')).toBeEnabled()
    expect(screen.getByTestId('login-email')).toHaveValue('a@b.test')
    expect(screen.getByTestId('login-password')).toHaveValue('secret-pass')
  })

  it('shows the lockout message on 429', async () => {
    mockApi({
      'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no'),
      'POST /v1/auth/login': () => errorResponse(429, 'rate_limited', 'slow down'),
    })
    wrap(<LoginPage />)
    const user = userEvent.setup()
    await user.type(screen.getByTestId('login-email'), 'a@b.test')
    await user.click(screen.getByTestId('login-submit'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent('Too many attempts')
  })
})

describe('signup', () => {
  it('posts the form and then tells the person to check their email', async () => {
    const { calls } = mockApi({
      'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no'),
      'POST /v1/auth/signup': () => new Response(null, { status: 202 }),
    })
    wrap(<SignupPage />)
    const user = userEvent.setup()
    await user.type(screen.getByTestId('signup-workspace'), 'Acme')
    await user.type(screen.getByTestId('signup-email'), 'o@acme.test')
    await user.type(screen.getByTestId('signup-password'), 'a-long-password')
    await user.click(screen.getByTestId('signup-submit'))
    expect(await screen.findByTestId('signup-sent')).toHaveTextContent('o@acme.test')
    const sent = calls.find((c) => c.path === '/v1/auth/signup')!
    expect(JSON.parse(sent.init.body as string)).toEqual({
      email: 'o@acme.test',
      password: 'a-long-password',
      workspaceName: 'Acme',
    })
  })

  it('keeps the form and shows the server message when the values are rejected', async () => {
    mockApi({
      'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no'),
      'POST /v1/auth/signup': () =>
        errorResponse(422, 'validation_failed', 'Some values are not valid.'),
    })
    wrap(<SignupPage />)
    const user = userEvent.setup()
    await user.type(screen.getByTestId('signup-email'), 'x@y.test')
    await user.click(screen.getByTestId('signup-submit'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent('not valid')
    expect(screen.getByTestId('signup-email')).toHaveValue('x@y.test')
  })
})

describe('verify', () => {
  it('verifies the emailed token', async () => {
    const { calls } = mockApi({
      'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no'),
      'POST /v1/auth/verify-email': () => new Response(null, { status: 204 }),
    })
    wrap(<VerifyPage />, '/verify?token=abc')
    expect(await screen.findByTestId('verify-done')).toBeInTheDocument()
    const call = calls.find((c) => c.path === '/v1/auth/verify-email')!
    expect(call.init.body).toBe('{"token":"abc"}')
  })

  it('posts a one-time token only once under StrictMode', async () => {
    let posts = 0
    mockApi({
      'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no'),
      'POST /v1/auth/verify-email': () =>
        ++posts === 1 ? new Response(null, { status: 204 }) : errorResponse(422, 'invalid', 'used'),
    })
    wrap(
      <StrictMode>
        <VerifyPage />
      </StrictMode>,
      '/verify?token=once',
    )
    expect(await screen.findByTestId('verify-done')).toBeInTheDocument()
    expect(posts).toBe(1)
  })

  it('explains a failed or missing token', async () => {
    mockApi({
      'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no'),
      'POST /v1/auth/verify-email': () => errorResponse(404, 'not_found', 'gone'),
    })
    const first = wrap(<VerifyPage />, '/verify?token=bad')
    await waitFor(() => expect(screen.getByTestId('verify-failed')).toBeInTheDocument())
    first.unmount()
    wrap(<VerifyPage />, '/verify')
    expect(screen.getByTestId('verify-failed')).toHaveTextContent('no verification token')
  })
})

describe('a new password', () => {
  const open = () => {
    mockApi({ 'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no') })
    wrap(<SignupPage />)
  }

  it('says how long it must be, and when it is long enough', async () => {
    const user = userEvent.setup()
    open()
    const rule = screen.getByText('10 characters or more')
    const mark = () => rule.querySelector('svg')?.innerHTML
    const before = mark()
    await user.type(screen.getByTestId('signup-password'), 'nine-char')
    expect(mark()).toBe(before)
    await user.type(screen.getByTestId('signup-password'), 's')
    expect(mark()).not.toBe(before)
  })

  it('names the tab after the page', () => {
    open()
    expect(document.title).toBe('Create your workspace | DueFlow')
  })
})
