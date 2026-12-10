import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api, beginSession, setCsrfToken, setUnauthorizedHandler } from './client'
import { errorResponse, jsonResponse, mockApi } from '../test/mockApi'

afterEach(() => {
  setCsrfToken(null)
  setUnauthorizedHandler(null)
  vi.unstubAllGlobals()
})

const unauthorized = () => errorResponse(401, 'unauthenticated', 'no session')

describe('the 401 hook', () => {
  it('fires once for each ordinary call that answers 401, and the call still rejects', async () => {
    mockApi({
      'GET /v1/cases': unauthorized,
      'POST /v1/cases': unauthorized,
      'PUT /v1/cases/c1': unauthorized,
      'PATCH /v1/cases/c1': unauthorized,
      'DELETE /v1/cases/c1': unauthorized,
    })
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    const calls = [
      () => api.get('/v1/cases'),
      () => api.post('/v1/cases', { a: 1 }),
      () => api.put('/v1/cases/c1', { a: 1 }),
      () => api.patch('/v1/cases/c1', { a: 1 }),
      () => api.del('/v1/cases/c1'),
    ]
    for (const [index, call] of calls.entries()) {
      const error = await call().catch((e: unknown) => e)
      expect(error).toBeInstanceOf(ApiError)
      expect((error as ApiError).status).toBe(401)
      expect(handler).toHaveBeenCalledTimes(index + 1)
    }
  })

  it('does not fire for sign-in, Google sign-in or the session bootstrap', async () => {
    mockApi({
      'POST /v1/auth/login': unauthorized,
      'POST /v1/auth/google': unauthorized,
      'GET /v1/me': unauthorized,
    })
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    await expect(api.post('/v1/auth/login', { email: 'a@b.test' })).rejects.toMatchObject({
      status: 401,
    })
    await expect(api.post('/v1/auth/google', {})).rejects.toMatchObject({ status: 401 })
    await expect(api.get('/v1/me')).rejects.toMatchObject({ status: 401 })
    expect(handler).not.toHaveBeenCalled()
  })

  it('matches the exclusions by exact method and path', async () => {
    mockApi({
      'POST /v1/auth/logout': unauthorized,
      'GET /v1/me/other': unauthorized,
      'GET /v1/auth/login': unauthorized,
    })
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    await expect(api.post('/v1/auth/logout')).rejects.toBeInstanceOf(ApiError)
    await expect(api.get('/v1/me/other')).rejects.toBeInstanceOf(ApiError)
    await expect(api.get('/v1/auth/login')).rejects.toBeInstanceOf(ApiError)
    expect(handler).toHaveBeenCalledTimes(3)
  })

  it('does not fire for other errors or successes', async () => {
    mockApi({
      'GET /v1/cases': () => jsonResponse({ items: [] }),
      'GET /v1/missing': () => errorResponse(403, 'forbidden', 'no'),
    })
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    await api.get('/v1/cases')
    await expect(api.get('/v1/missing')).rejects.toMatchObject({ status: 403 })
    expect(handler).not.toHaveBeenCalled()
  })

  it('stops firing once the handler is cleared', async () => {
    mockApi({ 'GET /v1/cases': unauthorized })
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    setUnauthorizedHandler(null)
    await expect(api.get('/v1/cases')).rejects.toMatchObject({ status: 401 })
    expect(handler).not.toHaveBeenCalled()
  })

  it('ignores a 401 from a request started before the current session began', async () => {
    let release: () => void = () => undefined
    mockApi({
      'GET /v1/cases': () =>
        new Promise<Response>((resolve) => (release = () => resolve(unauthorized()))),
    })
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    const stale = api.get('/v1/cases').catch((e: unknown) => e)
    await vi.waitFor(() => expect(fetch).toHaveBeenCalled())
    beginSession()
    release()
    const error = await stale
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).status).toBe(401)
    expect(handler).not.toHaveBeenCalled()
  })

  it('still fires for a 401 from a request started in the current session', async () => {
    mockApi({ 'GET /v1/cases': unauthorized })
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    beginSession()
    await expect(api.get('/v1/cases')).rejects.toMatchObject({ status: 401 })
    expect(handler).toHaveBeenCalledTimes(1)
  })
})

describe('state-changing helpers', () => {
  it('send the CSRF token on every change and none on a read', async () => {
    const { calls } = mockApi({
      'GET /v1/x': () => jsonResponse({}),
      'POST /v1/x': () => jsonResponse({}),
      'PUT /v1/x': () => jsonResponse({}),
      'PATCH /v1/x': () => jsonResponse({}),
      'DELETE /v1/x': () => new Response(null, { status: 204 }),
    })
    setCsrfToken('tok-9')
    await api.get('/v1/x')
    await api.post('/v1/x', { a: 1 })
    await api.put('/v1/x', { a: 1 })
    await api.patch('/v1/x', { a: 1 })
    await api.del('/v1/x')
    await api.upload('/v1/x', new FormData())
    const header = (i: number) => (calls[i].init.headers as Record<string, string>)['X-CSRF-Token']
    expect(header(0)).toBeUndefined()
    for (const i of [1, 2, 3, 4, 5]) expect(header(i)).toBe('tok-9')
    expect(calls.map((c) => c.method)).toEqual(['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'POST'])
  })

  it('patch sends a JSON body and del sends none', async () => {
    const { calls } = mockApi({
      'PATCH /v1/x': () => jsonResponse({ ok: true }),
      'DELETE /v1/x': () => new Response(null, { status: 204 }),
    })
    await expect(api.patch('/v1/x', { b: 2 })).resolves.toEqual({ ok: true })
    await expect(api.del('/v1/x')).resolves.toBeUndefined()
    expect(calls[0].init.body).toBe('{"b":2}')
    expect(calls[1].init.body).toBeUndefined()
    expect(calls[1].init.credentials).toBe('same-origin')
  })
})
