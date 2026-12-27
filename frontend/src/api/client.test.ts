import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api, errorText, messageFor, setCsrfToken } from './client'
import { errorResponse, jsonResponse, mockApi } from '../test/mockApi'

afterEach(() => {
  setCsrfToken(null)
  vi.unstubAllGlobals()
})

describe('api client', () => {
  it('adds the CSRF header to changes and not to reads', async () => {
    const { calls } = mockApi({
      'GET /v1/x': () => jsonResponse({ ok: true }),
      'POST /v1/x': () => jsonResponse({ ok: true }),
    })
    setCsrfToken('tok-123')
    await api.get('/v1/x')
    await api.post('/v1/x', { a: 1 })
    expect((calls[0].init.headers as Record<string, string>)['X-CSRF-Token']).toBeUndefined()
    expect((calls[1].init.headers as Record<string, string>)['X-CSRF-Token']).toBe('tok-123')
  })

  it('sends JSON bodies and same-origin credentials', async () => {
    const { calls } = mockApi({ 'PUT /v1/x': () => jsonResponse({}) })
    await api.put('/v1/x', { b: 2 })
    expect(calls[0].init.body).toBe('{"b":2}')
    expect(calls[0].init.credentials).toBe('same-origin')
  })

  it.each([
    [401, 'Please sign in again.'],
    [403, 'You do not have permission to do that.'],
    [404, 'We could not find that. It may have been removed.'],
    [429, 'Too many attempts. Wait a moment and try again.'],
    [500, 'Something went wrong on our side. Try again in a moment.'],
    [503, 'Something went wrong on our side. Try again in a moment.'],
  ])('shows a plain message for status %i', async (status, message) => {
    mockApi({ 'GET /v1/x': () => errorResponse(status, 'whatever', 'internal detail') })
    await expect(api.get('/v1/x')).rejects.toMatchObject({ status, message })
  })

  it('keeps the server message for a conflict and the details for the caller', async () => {
    mockApi({
      'POST /v1/x': () =>
        errorResponse(409, 'version_conflict', 'A newer version exists.', { currentVersion: 3 }),
    })
    const error = (await api.post('/v1/x').catch((e) => e)) as ApiError
    expect(error.code).toBe('version_conflict')
    expect(error.message).toBe('A newer version exists.')
    expect(error.details.currentVersion).toBe(3)
    expect(error.requestId).toBe('req-1')
  })

  it('turns a network failure into a plain error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')))
    await expect(api.get('/v1/x')).rejects.toMatchObject({ status: 0, code: 'network' })
  })

  it('returns nothing for 204 and tolerates a non-JSON error body', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValueOnce(new Response(null, { status: 204 }))
        .mockResolvedValueOnce(new Response('<html>', { status: 502 })),
    )
    expect(await api.post('/v1/x')).toBeUndefined()
    await expect(api.get('/v1/x')).rejects.toMatchObject({ status: 502 })
  })

  it('maps unknown errors and statuses to text', () => {
    expect(errorText(new Error('boom'))).toContain('could not be completed')
    expect(messageFor(418, 'teapot')).toBe('teapot')
    expect(messageFor(422)).toContain('not valid')
    expect(messageFor(413)).toContain('10 MB')
    expect(messageFor(429, '', '1500')).toBe('That was done too often. Try again in 25 minutes.')
    expect(messageFor(429, '', null)).toContain('Wait a moment')
  })
})
