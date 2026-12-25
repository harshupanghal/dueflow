import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SessionProvider } from '../api/session'
import { errorResponse, jsonResponse, mockApi } from '../test/mockApi'
import LoginPage from './LoginPage'
import SignupPage from './SignupPage'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
  delete window.google
})

const wrap = (ui: React.ReactNode, path = '/') =>
  render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <Routes>
          <Route path="/cases" element={<p data-testid="cases-page">cases</p>} />
          <Route path="/workspaces" element={<p data-testid="choose-page">choose</p>} />
          <Route path="*" element={ui} />
        </Routes>
      </SessionProvider>
    </MemoryRouter>,
  )

const signedOut = { 'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no') }
const me = {
  userId: 'u1',
  email: 'a@b.test',
  role: 'owner',
  workspaceId: 'w1',
  aiProcessingEnabled: false,
  csrfToken: 't',
}

const noAccount = (invitations: object[]) =>
  errorResponse(422, 'validation_failed', 'No account yet.', {
    reason: 'no_account',
    email: 'new@b.test',
    invitations,
  })

/** Stands in for Google's script: records the client ID and hands back the token callback. */
function fakeGoogle() {
  const seen: { clientId?: string; callback?: (r: { credential?: string }) => void } = {}
  window.google = {
    accounts: {
      id: {
        initialize: (o) => {
          seen.clientId = o.client_id
          seen.callback = o.callback
        },
        renderButton: (parent) => {
          parent.textContent = 'Continue with Google'
        },
      },
    },
  }
  return seen
}

describe('Google sign-in', () => {
  it('is hidden when no client ID is built in', () => {
    mockApi(signedOut)
    wrap(<LoginPage />)
    expect(screen.queryByTestId('google-signin')).not.toBeInTheDocument()
  })

  it('sends the identity token once and opens the workspace', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'cid.apps.googleusercontent.com')
    const google = fakeGoogle()
    const { calls } = mockApi({ ...signedOut, 'POST /v1/auth/google': () => jsonResponse(me) })
    wrap(<LoginPage />)
    expect(await screen.findByText('Continue with Google')).toBeInTheDocument()
    expect(google.clientId).toBe('cid.apps.googleusercontent.com')
    google.callback?.({ credential: 'id-token-1' })
    expect(await screen.findByTestId('cases-page')).toBeInTheDocument()
    const sent = calls.filter((c) => c.path === '/v1/auth/google')
    expect(sent).toHaveLength(1)
    expect(JSON.parse(String(sent[0].init.body))).toEqual({ idToken: 'id-token-1' })
  })

  it('shows why the server refused, e.g. no account yet', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'cid')
    const google = fakeGoogle()
    mockApi({
      ...signedOut,
      'POST /v1/auth/google': () =>
        errorResponse(
          422,
          'validation_failed',
          'There is no DueFlow account for this Google address yet. Create a workspace to sign up.',
        ),
    })
    wrap(<LoginPage />)
    await screen.findByText('Continue with Google')
    google.callback?.({ credential: 'id-token-1' })
    expect(await screen.findByTestId('error-message')).toHaveTextContent('Create a workspace')
  })

  it('asks a new person to name the workspace, then creates it with the same token', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'cid')
    const google = fakeGoogle()
    const { calls } = mockApi({
      ...signedOut,
      'POST /v1/auth/google': ({ init }) =>
        String(init.body).includes('workspaceName') ? jsonResponse(me) : noAccount([]),
    })
    wrap(<LoginPage />)
    await screen.findByText('Continue with Google')
    google.callback?.({ credential: 'id-token-2' })
    expect(await screen.findByText('Name your workspace')).toBeInTheDocument()
    expect(screen.getByText(/Google confirmed new@b.test/)).toBeInTheDocument()
    expect(screen.queryByTestId('error-message')).toBeNull()
    expect(screen.getByTestId('workspace-create')).toBeDisabled()
    const user = userEvent.setup()
    await user.type(screen.getByTestId('workspace-name'), 'Acme & Co')
    await user.click(screen.getByTestId('workspace-create'))
    expect(await screen.findByTestId('cases-page')).toBeInTheDocument()
    const sent = calls.filter((c) => c.path === '/v1/auth/google')
    expect(sent.map((c) => JSON.parse(String(c.init.body)))).toEqual([
      { idToken: 'id-token-2' },
      { idToken: 'id-token-2', workspaceName: 'Acme & Co' },
    ])
  })

  it('keeps a workspace name that was typed before pressing Google', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'cid')
    const google = fakeGoogle()
    mockApi({ ...signedOut, 'POST /v1/auth/google': () => noAccount([]) })
    wrap(<SignupPage />)
    await screen.findByText('Continue with Google')
    await userEvent.setup().type(screen.getByTestId('signup-workspace'), 'Acme & Co')
    google.callback?.({ credential: 'id-token-2' })
    expect(await screen.findByTestId('workspace-name')).toHaveValue('Acme & Co')
  })

  it('offers an invited person their invitation first', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'cid')
    const google = fakeGoogle()
    const { calls } = mockApi({
      ...signedOut,
      'POST /v1/auth/google': ({ init }) =>
        String(init.body).includes('inviteId')
          ? jsonResponse(me)
          : noAccount([{ inviteId: 'i1', workspaceName: 'Second', role: 'accounts-executive' }]),
    })
    wrap(<LoginPage />)
    await screen.findByText('Continue with Google')
    google.callback?.({ credential: 'id-token-3' })
    const invitation = await screen.findByTestId('invitation')
    expect(invitation).toHaveTextContent('SecondAccounts executive')
    await userEvent.click(invitation)
    expect(await screen.findByTestId('cases-page')).toBeInTheDocument()
    expect(JSON.parse(String(calls.at(-1)?.init.body))).toEqual({
      idToken: 'id-token-3',
      inviteId: 'i1',
    })
  })

  it('on sign-up, shows someone with an account their workspaces and adds another', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'cid')
    const google = fakeGoogle()
    mockApi({ ...signedOut, 'POST /v1/auth/google': () => jsonResponse(me) })
    wrap(<SignupPage />)
    await screen.findByText('Continue with Google')
    google.callback?.({ credential: 'id-token-4' })
    expect(await screen.findByTestId('choose-page')).toBeInTheDocument()
  })

  it('says so when Google returns no token', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'cid')
    const google = fakeGoogle()
    mockApi(signedOut)
    wrap(<LoginPage />)
    await screen.findByText('Continue with Google')
    google.callback?.({})
    expect(await screen.findByTestId('error-message')).toHaveTextContent('did not complete')
  })

  it('says so when the Google script cannot load', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', 'cid')
    mockApi(signedOut)
    wrap(<LoginPage />)
    const script = await waitFor(() => {
      const s = document.head.querySelector<HTMLScriptElement>('script[src*="accounts.google.com"]')
      expect(s).not.toBeNull()
      return s!
    })
    script.dispatchEvent(new Event('error'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent('did not complete')
  })
})

describe('verification help', () => {
  it('offers a new link when sign-in is refused for an unverified address', async () => {
    const { calls } = mockApi({
      ...signedOut,
      'POST /v1/auth/login': () =>
        errorResponse(403, 'forbidden', 'Verify your email address to sign in.', {
          reason: 'email_not_verified',
        }),
      'POST /v1/auth/verify-email/resend': () => new Response(null, { status: 202 }),
    })
    wrap(<LoginPage />)
    const user = userEvent.setup()
    await user.type(screen.getByTestId('login-email'), 'a@b.test')
    await user.type(screen.getByTestId('login-password'), 'secret-pass')
    await user.click(screen.getByTestId('login-submit'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent('Verify your email')
    await user.click(screen.getByTestId('resend-verification'))
    expect(await screen.findByTestId('resend-sent')).toBeInTheDocument()
    const sent = calls.find((c) => c.path === '/v1/auth/verify-email/resend')
    expect(JSON.parse(String(sent?.init.body))).toEqual({ email: 'a@b.test' })
  })

  it('says plainly when the page is opened from an address the server does not expect', async () => {
    mockApi({
      ...signedOut,
      'POST /v1/auth/signup': () =>
        errorResponse(403, 'forbidden', 'You are not allowed to do this.', {
          reason: 'csrf_invalid',
        }),
    })
    wrap(<SignupPage />)
    const user = userEvent.setup()
    await user.type(screen.getByTestId('signup-workspace'), 'Acme')
    await user.type(screen.getByTestId('signup-email'), 'a@b.test')
    await user.type(screen.getByTestId('signup-password'), 'secret-pass-1')
    await user.click(screen.getByTestId('signup-submit'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent('main address')
  })
})
