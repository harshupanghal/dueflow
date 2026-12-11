import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from './client'
import { SessionProvider, useSession } from './session'
import type { Job, Me } from './types'
import { usePolling } from './usePolling'
import { errorResponse, jsonResponse, mockApi } from '../test/mockApi'
import type { Call } from '../test/mockApi'

const job = (status: Job['status']): Job => ({ jobId: 'j1', status, failureReason: null })
const fetchJob = () => api.get<Job>('/v1/jobs/j1')
const isFinal = (j: Job) => j.status === 'succeeded' || j.status === 'failed'

const signedOut = () => errorResponse(401, 'unauthenticated', 'no session')

/** Answers each poll with the next scripted response; the last one repeats. `calls` holds the
 *  polls only, not the session's bootstrap request. */
function script(...responses: Array<() => Response | Promise<Response>>) {
  let index = 0
  const calls: Call[] = []
  mockApi({
    'GET /v1/me': signedOut,
    'GET /v1/jobs/j1': (call) => {
      calls.push(call)
      return responses[Math.min(index++, responses.length - 1)]()
    },
  })
  return { calls }
}

// The hook follows the session key, so every test renders it inside the session provider.
const wrapper = SessionProvider

const running = () => jsonResponse(job('running'))
const failing = () => errorResponse(500, 'error', 'boom')

async function advance(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms)
  })
}

let visibility: DocumentVisibilityState = 'visible'

beforeEach(() => {
  vi.useFakeTimers()
  visibility = 'visible'
  vi.spyOn(document, 'visibilityState', 'get').mockImplementation(() => visibility)
})

afterEach(() => {
  vi.useRealTimers()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('usePolling', () => {
  it('polls every 2000 ms after the previous poll settles', async () => {
    const { calls } = script(running)
    renderHook(() => usePolling(fetchJob, isFinal), { wrapper })
    await advance(0)
    expect(calls).toHaveLength(1)
    await advance(1999)
    expect(calls).toHaveLength(1)
    await advance(1)
    expect(calls).toHaveLength(2)
    await advance(2000)
    expect(calls).toHaveLength(3)
  })

  it('never has more than one request in flight', async () => {
    let release: (r: Response) => void = () => undefined
    const { calls } = script(() => new Promise<Response>((resolve) => (release = resolve)), running)
    renderHook(() => usePolling(fetchJob, isFinal), { wrapper })
    await advance(10_000)
    expect(calls).toHaveLength(1)
    await act(async () => release(running()))
    await advance(1999)
    expect(calls).toHaveLength(1)
    await advance(1)
    expect(calls).toHaveLength(2)
  })

  it('stops at a final status and keeps the final data', async () => {
    const { calls } = script(running, () => jsonResponse(job('succeeded')))
    const { result } = renderHook(() => usePolling(fetchJob, isFinal), { wrapper })
    await advance(2000)
    expect(calls).toHaveLength(2)
    expect(result.current.data?.status).toBe('succeeded')
    expect(result.current.stopped).toBe(true)
    await advance(10_000)
    expect(calls).toHaveLength(2)
  })

  it('stops when unmounted', async () => {
    const { calls } = script(running)
    const { unmount } = renderHook(() => usePolling(fetchJob, isFinal), { wrapper })
    await advance(0)
    unmount()
    await advance(10_000)
    expect(calls).toHaveLength(1)
  })

  it('backs off to 4 s then 8 s, and stops with the error after three failures', async () => {
    const { calls } = script(failing)
    const { result } = renderHook(() => usePolling(fetchJob, isFinal), { wrapper })
    await advance(0)
    expect(calls).toHaveLength(1)
    await advance(3999)
    expect(calls).toHaveLength(1)
    await advance(1)
    expect(calls).toHaveLength(2)
    await advance(7999)
    expect(calls).toHaveLength(2)
    await advance(1)
    expect(calls).toHaveLength(3)
    expect(result.current.stopped).toBe(true)
    expect(result.current.error).toMatchObject({ status: 500 })
    await advance(30_000)
    expect(calls).toHaveLength(3)
  })

  it('retry restarts polling after it stopped', async () => {
    const { calls } = script(failing, failing, failing, running)
    const { result } = renderHook(() => usePolling(fetchJob, isFinal), { wrapper })
    await advance(12_000)
    expect(calls).toHaveLength(3)
    expect(result.current.stopped).toBe(true)
    await act(async () => result.current.retry())
    await advance(0)
    expect(calls).toHaveLength(4)
    expect(result.current.stopped).toBe(false)
    expect(result.current.error).toBeNull()
    expect(result.current.data?.status).toBe('running')
    await advance(2000)
    expect(calls).toHaveLength(5)
  })

  it('a success between failures resets the wait to 2 s', async () => {
    const { calls } = script(failing, running, failing, failing, running)
    const { result } = renderHook(() => usePolling(fetchJob, isFinal), { wrapper })
    await advance(0)
    await advance(4000)
    expect(calls).toHaveLength(2)
    await advance(2000)
    expect(calls).toHaveLength(3)
    await advance(4000)
    await advance(8000)
    expect(calls).toHaveLength(5)
    expect(result.current.stopped).toBe(false)
  })

  it('sends nothing while the tab is hidden and resumes when it is visible', async () => {
    visibility = 'hidden'
    const { calls } = script(running)
    renderHook(() => usePolling(fetchJob, isFinal), { wrapper })
    await advance(10_000)
    expect(calls).toHaveLength(0)
    visibility = 'visible'
    await act(async () => {
      document.dispatchEvent(new Event('visibilitychange'))
    })
    await advance(0)
    expect(calls).toHaveLength(1)
    visibility = 'hidden'
    await advance(10_000)
    expect(calls).toHaveLength(1)
  })

  it('does not poll while disabled', async () => {
    const { calls } = script(running)
    renderHook(() => usePolling(fetchJob, isFinal, { enabled: false }), { wrapper })
    await advance(10_000)
    expect(calls).toHaveLength(0)
  })
})

describe('usePolling across sessions', () => {
  const userA: Me = {
    userId: 'u-a',
    email: 'a@example.test',
    role: 'owner',
    workspaceId: 'w-1',
    aiProcessingEnabled: true,
    csrfToken: 'csrf-a',
  }
  let signedIn: Me | null
  let failing: boolean
  let holdNext: boolean
  let release: () => void
  let seen: Array<string | undefined>

  /** Each poll answers with a running job named after the workspace signed in when it started. */
  function serve() {
    const calls: Call[] = []
    mockApi({
      'GET /v1/me': signedOut,
      'POST /v1/auth/login': () => jsonResponse(signedIn),
      'GET /v1/jobs/j1': (call) => {
        calls.push(call)
        if (failing) return errorResponse(500, 'error', 'boom')
        const jobId = `job-${signedIn?.workspaceId ?? 'none'}`
        const answer = jsonResponse({ jobId, status: 'running', failureReason: null })
        if (!holdNext) return answer
        holdNext = false
        return new Promise<Response>((resolve) => (release = () => resolve(answer)))
      },
    })
    return calls
  }

  /** Renders the hook, signs in as A and polls until A's job is held. */
  async function pollAsA() {
    const calls = serve()
    const hook = renderHook(
      () => {
        const poll = usePolling(fetchJob, isFinal)
        seen.push(poll.data?.jobId)
        return { poll, session: useSession() }
      },
      { wrapper },
    )
    await advance(0)
    signedIn = userA
    await act(() => hook.result.current.session.signIn({ email: userA.email, password: 'pw' })) // pragma: allowlist secret
    await advance(2000)
    expect(hook.result.current.poll.data?.jobId).toBe('job-w-1')
    return { calls, result: hook.result }
  }

  beforeEach(() => {
    signedIn = null
    failing = false
    holdNext = false
    release = () => undefined
    seen = []
  })

  it('drops the data on resetAll, ignores the older answer and restarts at 2 s', async () => {
    const { calls, result } = await pollAsA()
    holdNext = true
    await advance(2000)
    const before = calls.length
    signedIn = null
    const from = seen.length
    act(() => result.current.session.resetAll())
    expect(result.current.poll.data).toBeUndefined()
    expect(result.current.poll.error).toBeNull()
    expect(result.current.poll.stopped).toBe(false)
    await advance(0)
    expect(calls).toHaveLength(before + 1)
    expect(result.current.poll.data?.jobId).toBe('job-none')
    await act(async () => release())
    await advance(0)
    expect(result.current.poll.data?.jobId).toBe('job-none')
    await advance(1999)
    expect(calls).toHaveLength(before + 1)
    await advance(1)
    expect(calls).toHaveLength(before + 2)
    expect(seen.slice(from)).not.toContain('job-w-1')
  })

  it('drops the data when the sign-in changes the workspace', async () => {
    const { calls, result } = await pollAsA()
    holdNext = true
    await advance(2000)
    const before = calls.length
    const from = seen.length
    signedIn = { ...userA, workspaceId: 'w-2' }
    await act(() => result.current.session.signIn({ email: userA.email, password: 'pw' })) // pragma: allowlist secret
    expect(result.current.poll.stopped).toBe(false)
    await advance(0)
    expect(calls).toHaveLength(before + 1)
    expect(result.current.poll.data?.jobId).toBe('job-w-2')
    await act(async () => release())
    await advance(1999)
    expect(result.current.poll.data?.jobId).toBe('job-w-2')
    expect(calls).toHaveLength(before + 1)
    await advance(1)
    expect(calls).toHaveLength(before + 2)
    expect(seen.slice(from)).not.toContain('job-w-1')
  })

  it('clears the error and restarts after it stopped on three failures', async () => {
    const { calls, result } = await pollAsA()
    failing = true
    await advance(2000 + 4000 + 8000)
    expect(result.current.poll.stopped).toBe(true)
    expect(result.current.poll.error).toMatchObject({ status: 500 })
    const before = calls.length
    await advance(30_000)
    expect(calls).toHaveLength(before)
    failing = false
    signedIn = null
    act(() => result.current.session.resetAll())
    expect(result.current.poll.stopped).toBe(false)
    expect(result.current.poll.error).toBeNull()
    expect(result.current.poll.data).toBeUndefined()
    await advance(0)
    expect(calls).toHaveLength(before + 1)
    expect(result.current.poll.data?.jobId).toBe('job-none')
    await advance(2000)
    expect(calls).toHaveLength(before + 2)
  })
})
