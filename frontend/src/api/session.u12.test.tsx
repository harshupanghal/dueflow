import { act, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api, setCsrfToken } from './client'
import { SESSION_ENDED_NOTICE, SessionProvider, useSession } from './session'
import type { Me } from './types'
import { useResource } from './useResource'
import { errorResponse, jsonResponse, mockApi } from '../test/mockApi'
import type { Call } from '../test/mockApi'

const PASSWORD = 'pw-Known-Secret-123' // pragma: allowlist secret
const userA: Me = {
  userId: 'u-a',
  email: 'a@example.test',
  role: 'owner',
  workspaceId: 'w-1',
  aiProcessingEnabled: true,
  csrfToken: 'csrf-Known-AAA',
}
const userB: Me = {
  ...userA,
  userId: 'u-b',
  email: 'b@example.test',
  workspaceId: 'w-2',
  csrfToken: 'csrf-Known-BBB',
}

let session: ReturnType<typeof useSession>
let reloadData: () => void
let rendered: string[] = []

/** Shows the signed-in user's data through the resource hook and records every text it renders.
 *  It stays mounted across sign-out and sign-in, so only the session key can drop its data. */
function Probe() {
  session = useSession()
  const data = useResource(() => api.get<{ text: string }>('/v1/data'), [])
  reloadData = data.reload
  const text = data.state === 'ready' ? (data.data?.text ?? '') : data.state
  rendered.push(text)
  return <p data-testid="data">{text}</p>
}

let signedIn: Me | null = null
let holdData: (() => void) | null = null
let delayFor: string | null = null

function serve(overrides: Record<string, () => Response | Promise<Response>> = {}) {
  return mockApi({
    'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no'),
    'POST /v1/auth/login': () => jsonResponse(signedIn),
    'POST /v1/auth/logout': () => {
      signedIn = null
      return new Response(null, { status: 204 })
    },
    'GET /v1/data': () => {
      if (!signedIn) return errorResponse(401, 'unauthenticated', 'no')
      const body = jsonResponse({ text: `data of ${signedIn.userId} in ${signedIn.workspaceId}` })
      if (delayFor !== signedIn.workspaceId) return body
      return new Promise<Response>((resolve) => (holdData = () => resolve(body)))
    },
    'GET /v1/cases': () => errorResponse(401, 'unauthenticated', 'expired'),
    'POST /v1/x': () => jsonResponse({}),
    ...overrides,
  })
}

async function signIn(me: Me) {
  signedIn = me
  await act(() => session.signIn({ email: me.email, password: PASSWORD }))
}

const A_TEXT = 'data of u-a in w-1'

beforeEach(() => {
  rendered = []
  signedIn = null
  holdData = null
  delayFor = null
  localStorage.clear()
  sessionStorage.clear()
})

afterEach(() => {
  setCsrfToken(null)
  vi.unstubAllGlobals()
})

async function startAsA(overrides: Parameters<typeof serve>[0] = {}) {
  const mock = serve(overrides)
  render(
    <SessionProvider>
      <Probe />
    </SessionProvider>,
  )
  await waitFor(() => expect(screen.getByTestId('data')).toHaveTextContent('error'))
  await signIn(userA)
  expect(session.me?.userId).toBe('u-a')
  act(() => reloadData())
  await waitFor(() => expect(screen.getByTestId('data')).toHaveTextContent(A_TEXT))
  return mock
}

describe('session reset on 401', () => {
  it('clears me and the CSRF token and exposes the session-ended notice', async () => {
    const { calls } = await startAsA()
    await act(() => expect(api.get('/v1/cases')).rejects.toMatchObject({ status: 401 }))
    await waitFor(() => expect(session.me).toBeNull())
    expect(session.notice).toBe(SESSION_ENDED_NOTICE)
    await act(() => api.post('/v1/x', {}))
    const post = calls.filter((c) => c.path === '/v1/x').at(-1)
    expect((post?.init.headers as Record<string, string>)['X-CSRF-Token']).toBeUndefined()
  })

  it('does not raise the notice for the bootstrap 401, and a sign-in clears it', async () => {
    await startAsA()
    expect(session.notice).toBeNull()
    await act(() => expect(api.get('/v1/cases')).rejects.toMatchObject({ status: 401 }))
    await waitFor(() => expect(session.notice).toBe(SESSION_ENDED_NOTICE))
    await signIn(userA)
    expect(session.notice).toBeNull()
  })
})

describe('no earlier data after sign-out and another sign-in', () => {
  it('drops A on sign-out and never shows A again while B loads', async () => {
    await startAsA()
    await act(() => session.signOut())
    expect(screen.getByTestId('data')).not.toHaveTextContent(A_TEXT)
    const from = rendered.length
    delayFor = 'w-2'
    await signIn(userB)
    act(() => reloadData())
    await waitFor(() => expect(holdData).not.toBeNull())
    expect(screen.getByTestId('data')).toHaveTextContent('loading')
    await act(async () => holdData?.())
    await waitFor(() => expect(screen.getByTestId('data')).toHaveTextContent('data of u-b'))
    expect(rendered.slice(from)).not.toContain(A_TEXT)
  })

  it('clears the data even when the logout call fails', async () => {
    await startAsA({ 'POST /v1/auth/logout': () => errorResponse(500, 'error', 'down') })
    // The server still answers for A, slowly: whatever is on screen meanwhile must not be A's data.
    delayFor = 'w-1'
    const from = rendered.length
    let failure: unknown
    await act(() => session.signOut().catch((e: unknown) => (failure = e)))
    expect(failure).toMatchObject({ status: 500 })
    expect(session.me).toBeNull()
    expect(screen.getByTestId('data')).toHaveTextContent('loading')
    expect(rendered.slice(from)).not.toContain(A_TEXT)
  })

  it('drops the data when the same person signs in to another workspace', async () => {
    const otherWorkspace: Me = { ...userA, workspaceId: 'w-2' }
    await startAsA()
    const from = rendered.length
    delayFor = 'w-2'
    await signIn(otherWorkspace)
    expect(screen.getByTestId('data')).toHaveTextContent('loading')
    await waitFor(() => expect(holdData).not.toBeNull())
    await act(async () => holdData?.())
    await waitFor(() => expect(screen.getByTestId('data')).toHaveTextContent('data of u-a in w-2'))
    expect(rendered.slice(from)).not.toContain(A_TEXT)
  })
})

describe('a 401 from an earlier session', () => {
  let releaseStale: (() => void) | null = null
  const held = {
    'GET /v1/held': () =>
      new Promise<Response>(
        (resolve) => (releaseStale = () => resolve(errorResponse(401, 'unauthenticated', 'old'))),
      ),
  }
  beforeEach(() => {
    releaseStale = null
  })

  /** Starts a request as A whose 401 answer is held until `releaseStale` is called. */
  async function startStaleRequest() {
    const mock = await startAsA(held)
    const stale = api.get('/v1/held').catch((e: unknown) => e)
    await waitFor(() => expect(releaseStale).not.toBeNull())
    return { mock, stale }
  }

  async function releaseAndCheck(stale: Promise<unknown>, me: Me, text: string, calls: Call[]) {
    await act(async () => releaseStale?.())
    expect(await stale).toMatchObject({ status: 401 })
    expect(session.me?.userId).toBe(me.userId)
    expect(session.me?.workspaceId).toBe(me.workspaceId)
    expect(session.notice).toBeNull()
    expect(screen.getByTestId('data')).toHaveTextContent(text)
    await act(() => api.post('/v1/x', {}))
    const post = calls.filter((c) => c.path === '/v1/x').at(-1)
    expect((post?.init.headers as Record<string, string>)['X-CSRF-Token']).toBe(me.csrfToken)
  }

  it('does not end B after sign-out and sign-in as B', async () => {
    const { mock, stale } = await startStaleRequest()
    await act(() => session.signOut())
    await signIn(userB)
    act(() => reloadData())
    await waitFor(() => expect(screen.getByTestId('data')).toHaveTextContent('data of u-b in w-2'))
    await releaseAndCheck(stale, userB, 'data of u-b in w-2', mock.calls)
  })

  it('does not end the session after a switch to another workspace', async () => {
    const otherWorkspace: Me = { ...userA, workspaceId: 'w-2', csrfToken: 'csrf-Known-W2' }
    const { mock, stale } = await startStaleRequest()
    await signIn(otherWorkspace)
    await waitFor(() => expect(screen.getByTestId('data')).toHaveTextContent('data of u-a in w-2'))
    await releaseAndCheck(stale, otherWorkspace, 'data of u-a in w-2', mock.calls)
  })

  it('still ends B when the 401 is for a request started after B signed in', async () => {
    await startAsA()
    await act(() => session.signOut())
    await signIn(userB)
    expect(session.me?.userId).toBe('u-b')
    await act(() => expect(api.get('/v1/cases')).rejects.toMatchObject({ status: 401 }))
    await waitFor(() => expect(session.me).toBeNull())
    expect(session.notice).toBe(SESSION_ENDED_NOTICE)
  })
})

describe('browser storage', () => {
  it('holds no password or token after sign-in', async () => {
    await startAsA()
    for (const storage of [localStorage, sessionStorage]) {
      expect(storage.length).toBe(0)
      for (let i = 0; i < storage.length; i++) {
        const key = storage.key(i) ?? ''
        const value = storage.getItem(key) ?? ''
        expect(key + value).not.toContain(PASSWORD)
        expect(key + value).not.toContain(userA.csrfToken)
      }
    }
    expect(document.cookie).not.toContain(PASSWORD)
    expect(document.cookie).not.toContain(userA.csrfToken)
  })
})
