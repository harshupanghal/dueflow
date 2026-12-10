import { useCallback, useEffect, useRef, useState } from 'react'
import type { DependencyList } from 'react'
import { useSession } from './session'

// The one owner of loading, empty and error state for data a screen reads (NFR5.4, NFR5.6). Each
// request gets a number; only the newest one may change the state, so a slow, older response never
// overwrites newer data. A session reset (sign-out, 401, another identity) drops the data at once.

export type ResourceState = 'idle' | 'loading' | 'ready' | 'empty' | 'error'

export interface Page<T> {
  items: T[]
  nextCursor: string | null
}

interface Snapshot<T> {
  sessionKey: number
  state: ResourceState
  data: T | undefined
  error: unknown
}

function isEmptyResult(value: unknown): boolean {
  if (Array.isArray(value)) return value.length === 0
  const items = (value as { items?: unknown } | null)?.items
  return Array.isArray(items) && items.length === 0
}

const loading = (sessionKey: number) =>
  ({ sessionKey, state: 'loading', data: undefined, error: null }) as const

/** Shared request bookkeeping: a snapshot tagged with the session it belongs to, plus a counter. */
function useSnapshot<T>() {
  const { sessionKey } = useSession()
  const [snapshot, setSnapshot] = useState<Snapshot<T>>(() => loading(sessionKey))
  const latest = useRef(0)
  // Data from an earlier session never renders, not even for the one render before the reload.
  const visible: Snapshot<T> = snapshot.sessionKey === sessionKey ? snapshot : loading(sessionKey)
  return { sessionKey, visible, setSnapshot, latest }
}

export function useResource<T>(fetcher: () => Promise<T>, deps: DependencyList) {
  const { sessionKey, visible, setSnapshot, latest } = useSnapshot<T>()
  const [reloads, setReloads] = useState(0)

  useEffect(() => {
    const id = ++latest.current
    setSnapshot(loading(sessionKey))
    fetcher().then(
      (data) => {
        if (id !== latest.current) return
        const state = isEmptyResult(data) ? 'empty' : 'ready'
        setSnapshot({ sessionKey, state, data, error: null })
      },
      (error: unknown) => {
        if (id === latest.current)
          setSnapshot({ sessionKey, state: 'error', data: undefined, error })
      },
    )
    // `fetcher` is usually an inline function; the caller's deps say when it changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, sessionKey, reloads])

  const reload = useCallback(() => setReloads((n) => n + 1), [])
  return { state: visible.state, data: visible.data, error: visible.error, reload }
}

/** Cursor paging over `{ items, nextCursor }`: one page at first, the next only on `loadMore`. A
 *  failed `loadMore` keeps the items shown and sets `error` while `state` stays `ready`. */
export function usePagedResource<T>(
  fetchPage: (cursor: string | null) => Promise<Page<T>>,
  deps: DependencyList,
) {
  const { sessionKey, visible, setSnapshot, latest } = useSnapshot<Page<T>>()
  const [reloads, setReloads] = useState(0)
  const [loadingMore, setLoadingMore] = useState(false)
  const fetchRef = useRef(fetchPage)

  useEffect(() => {
    fetchRef.current = fetchPage
  })

  useEffect(() => {
    const id = ++latest.current
    setSnapshot(loading(sessionKey))
    setLoadingMore(false)
    fetchPage(null).then(
      (page) => {
        if (id !== latest.current) return
        const state = page.items.length === 0 ? 'empty' : 'ready'
        setSnapshot({ sessionKey, state, data: page, error: null })
      },
      (error: unknown) => {
        if (id === latest.current)
          setSnapshot({ sessionKey, state: 'error', data: undefined, error })
      },
    )
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, sessionKey, reloads])

  const cursor = visible.state === 'ready' ? (visible.data?.nextCursor ?? null) : null
  const hasMore = cursor !== null

  const loadMore = useCallback(() => {
    if (cursor === null || loadingMore) return
    const id = ++latest.current
    setLoadingMore(true)
    fetchRef.current(cursor).then(
      (page) => {
        if (id !== latest.current) return
        setLoadingMore(false)
        setSnapshot((s) => ({
          sessionKey,
          state: 'ready',
          data: { items: [...(s.data?.items ?? []), ...page.items], nextCursor: page.nextCursor },
          error: null,
        }))
      },
      (error: unknown) => {
        if (id !== latest.current) return
        setLoadingMore(false)
        setSnapshot((s) => ({ ...s, error }))
      },
    )
  }, [cursor, loadingMore, sessionKey, setSnapshot, latest])

  const reload = useCallback(() => setReloads((n) => n + 1), [])
  return {
    state: visible.state,
    data: visible.data?.items,
    error: visible.error,
    reload,
    loadMore,
    hasMore,
    loadingMore,
  }
}
