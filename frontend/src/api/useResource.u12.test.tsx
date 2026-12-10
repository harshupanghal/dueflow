import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from './client'
import { SessionProvider } from './session'
import { usePagedResource, useResource } from './useResource'
import type { Page } from './useResource'
import { errorResponse, jsonResponse, mockApi } from '../test/mockApi'
import type { Call } from '../test/mockApi'

afterEach(() => vi.unstubAllGlobals())

const wrapper = ({ children }: { children: ReactNode }) => (
  <SessionProvider>{children}</SessionProvider>
)
const signedOut = () => errorResponse(401, 'unauthenticated', 'no')
const query = (call: Call) => new URL(call.path, 'http://x').searchParams
const thingCalls = (calls: Call[]) => calls.filter((c) => c.path.startsWith('/v1/things'))

describe('useResource', () => {
  it('is loading from the first render until the data arrives, then ready', async () => {
    let release: (r: Response) => void = () => undefined
    mockApi({
      'GET /v1/me': signedOut,
      'GET /v1/things': () => new Promise<Response>((resolve) => (release = resolve)),
    })
    const seen: string[] = []
    const { result } = renderHook(
      () => {
        const r = useResource(() => api.get<string[]>('/v1/things'), [])
        seen.push(r.state)
        return r
      },
      { wrapper },
    )
    expect(seen[0]).toBe('loading')
    expect(result.current.data).toBeUndefined()
    await act(async () => release(jsonResponse(['a'])))
    await waitFor(() => expect(result.current.state).toBe('ready'))
    expect(result.current.data).toEqual(['a'])
    // Every render before the data arrived said loading; none showed blank content as ready.
    expect(seen.slice(0, seen.indexOf('ready')).every((s) => s === 'loading')).toBe(true)
  })

  it.each([[[]], [{ items: [], nextCursor: null }]])('gives empty for %j', async (body) => {
    mockApi({ 'GET /v1/me': signedOut, 'GET /v1/things': () => jsonResponse(body) })
    const { result } = renderHook(() => useResource(() => api.get('/v1/things'), []), { wrapper })
    await waitFor(() => expect(result.current.state).toBe('empty'))
  })

  it('keeps the thrown error and recovers on reload', async () => {
    let fail = true
    mockApi({
      'GET /v1/me': signedOut,
      'GET /v1/things': () => (fail ? errorResponse(500, 'error', 'boom') : jsonResponse(['b'])),
    })
    const { result } = renderHook(() => useResource(() => api.get('/v1/things'), []), { wrapper })
    await waitFor(() => expect(result.current.state).toBe('error'))
    expect(result.current.error).toMatchObject({ status: 500 })
    fail = false
    act(() => result.current.reload())
    expect(result.current.state).toBe('loading')
    await waitFor(() => expect(result.current.state).toBe('ready'))
    expect(result.current.data).toEqual(['b'])
    expect(result.current.error).toBeNull()
  })

  it('keeps the newer data when an older request resolves last', async () => {
    const pending: Record<string, (r: Response) => void> = {}
    mockApi({
      'GET /v1/me': signedOut,
      'GET /v1/things': (call) =>
        new Promise<Response>((resolve) => (pending[query(call).get('q') ?? ''] = resolve)),
    })
    const { result, rerender } = renderHook(
      ({ q }) => useResource(() => api.get<string[]>(`/v1/things?q=${q}`), [q]),
      { wrapper, initialProps: { q: 'old' } },
    )
    await waitFor(() => expect(pending.old).toBeDefined())
    rerender({ q: 'new' })
    await waitFor(() => expect(pending.new).toBeDefined())
    await act(async () => pending.new(jsonResponse(['new'])))
    await waitFor(() => expect(result.current.data).toEqual(['new']))
    await act(async () => pending.old(jsonResponse(['old'])))
    expect(result.current.data).toEqual(['new'])
    expect(result.current.state).toBe('ready')
  })
})

describe('usePagedResource', () => {
  const pages: Record<string, Page<string>> = {
    first: { items: ['a', 'b'], nextCursor: 'c2' },
    c2: { items: ['c'], nextCursor: null },
    other: { items: ['x'], nextCursor: 'c9' },
  }
  const fetchPage = (filter: string) => (cursor: string | null) =>
    api.get<Page<string>>(`/v1/things?filter=${filter}${cursor ? `&cursor=${cursor}` : ''}`)

  function serve() {
    return mockApi({
      'GET /v1/me': signedOut,
      'GET /v1/things': (call) => {
        const q = query(call)
        if (q.get('filter') === 'other') return jsonResponse(pages.other)
        return jsonResponse(pages[q.get('cursor') ?? 'first'])
      },
    })
  }

  it('requests one page and asks for the next only on loadMore', async () => {
    const { calls } = serve()
    const { result } = renderHook(() => usePagedResource(fetchPage('all'), ['all']), { wrapper })
    await waitFor(() => expect(result.current.state).toBe('ready'))
    expect(thingCalls(calls)).toHaveLength(1)
    expect(query(thingCalls(calls)[0]).has('cursor')).toBe(false)
    expect(result.current.data).toEqual(['a', 'b'])
    expect(result.current.hasMore).toBe(true)
    await new Promise((r) => setTimeout(r, 20))
    expect(thingCalls(calls)).toHaveLength(1)

    act(() => result.current.loadMore())
    await waitFor(() => expect(result.current.data).toEqual(['a', 'b', 'c']))
    expect(query(thingCalls(calls)[1]).get('cursor')).toBe('c2')
    expect(result.current.hasMore).toBe(false)
    act(() => result.current.loadMore())
    expect(thingCalls(calls)).toHaveLength(2)
  })

  it('restarts from page one with no cursor when deps change', async () => {
    const { calls } = serve()
    const { result, rerender } = renderHook(({ f }) => usePagedResource(fetchPage(f), [f]), {
      wrapper,
      initialProps: { f: 'all' },
    })
    await waitFor(() => expect(result.current.state).toBe('ready'))
    act(() => result.current.loadMore())
    await waitFor(() => expect(result.current.data).toEqual(['a', 'b', 'c']))
    rerender({ f: 'other' })
    await waitFor(() => expect(result.current.data).toEqual(['x']))
    const last = thingCalls(calls).at(-1) as Call
    expect(query(last).get('filter')).toBe('other')
    expect(query(last).has('cursor')).toBe(false)
  })

  it('ignores a next page that arrives after the deps changed', async () => {
    let release: (r: Response) => void = () => undefined
    mockApi({
      'GET /v1/me': signedOut,
      'GET /v1/things': (call) => {
        const q = query(call)
        if (q.get('cursor')) return new Promise<Response>((resolve) => (release = resolve))
        return jsonResponse(q.get('filter') === 'other' ? pages.other : pages.first)
      },
    })
    const { result, rerender } = renderHook(({ f }) => usePagedResource(fetchPage(f), [f]), {
      wrapper,
      initialProps: { f: 'all' },
    })
    await waitFor(() => expect(result.current.state).toBe('ready'))
    act(() => result.current.loadMore())
    rerender({ f: 'other' })
    await waitFor(() => expect(result.current.data).toEqual(['x']))
    await act(async () => release(jsonResponse(pages.c2)))
    expect(result.current.data).toEqual(['x'])
  })

  it('keeps the items and exposes the error when loadMore fails', async () => {
    mockApi({
      'GET /v1/me': signedOut,
      'GET /v1/things': (call) =>
        query(call).get('cursor') ? errorResponse(500, 'error', 'boom') : jsonResponse(pages.first),
    })
    const { result } = renderHook(() => usePagedResource(fetchPage('all'), ['all']), { wrapper })
    await waitFor(() => expect(result.current.state).toBe('ready'))
    act(() => result.current.loadMore())
    await waitFor(() => expect(result.current.error).toMatchObject({ status: 500 }))
    expect(result.current.data).toEqual(['a', 'b'])
    expect(result.current.state).toBe('ready')
    expect(result.current.hasMore).toBe(true)
  })

  it('gives empty when the first page has no items', async () => {
    mockApi({
      'GET /v1/me': signedOut,
      'GET /v1/things': () => jsonResponse({ items: [], nextCursor: null }),
    })
    const { result } = renderHook(() => usePagedResource(fetchPage('all'), ['all']), { wrapper })
    await waitFor(() => expect(result.current.state).toBe('empty'))
    expect(result.current.hasMore).toBe(false)
  })
})
