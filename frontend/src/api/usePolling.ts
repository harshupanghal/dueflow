import { useCallback, useEffect, useRef, useState } from 'react'
import { useSession } from './session'

// The one polling helper (NFR5.5). A poll is scheduled only after the previous one settles, so
// requests never overlap. Waits: 2 s after a success, 4 s then 8 s after failures (capped at 10 s);
// three failures in a row stop it until `retry`. Nothing is sent while the browser tab is hidden.
// A session change (reset, another user or workspace) drops the held data and error, ignores any
// answer to a request from before it, and restarts polling from scratch.
const INTERVAL_MS = 2000
const MAX_WAIT_MS = 10_000
const MAX_FAILURES = 3

interface Options {
  enabled?: boolean
}

export interface Polling<T> {
  data: T | undefined
  error: unknown
  stopped: boolean
  retry: () => void
}

interface Held<T> {
  sessionKey: number
  data: T | undefined
  error: unknown
  stopped: boolean
}

const fresh = (sessionKey: number) =>
  ({ sessionKey, data: undefined, error: null, stopped: false }) as const

export function usePolling<T>(
  fetcher: () => Promise<T>,
  isFinal: (result: T) => boolean,
  options: Options = {},
): Polling<T> {
  const enabled = options.enabled ?? true
  const { sessionKey } = useSession()
  const [held, setHeld] = useState<Held<T>>(() => fresh(sessionKey))
  const [run, setRun] = useState(0)
  const fetcherRef = useRef(fetcher)
  const isFinalRef = useRef(isFinal)

  useEffect(() => {
    fetcherRef.current = fetcher
    isFinalRef.current = isFinal
  })

  useEffect(() => {
    if (!enabled) return
    let live = true
    let timer: ReturnType<typeof setTimeout> | undefined
    let due = false
    let failures = 0
    // Starts from an empty record when the held one belongs to an earlier session.
    const update = (next: Partial<Held<T>>) =>
      setHeld((h) => ({ ...(h.sessionKey === sessionKey ? h : fresh(sessionKey)), ...next }))

    const poll = async () => {
      if (document.visibilityState === 'hidden') {
        due = true
        return
      }
      try {
        const result = await fetcherRef.current()
        if (!live) return
        failures = 0
        const final = isFinalRef.current(result)
        update({ data: result, error: null, stopped: final })
        if (final) return
      } catch (e) {
        if (!live) return
        failures += 1
        update({ error: e, stopped: failures >= MAX_FAILURES })
        if (failures >= MAX_FAILURES) return
      }
      timer = setTimeout(poll, Math.min(INTERVAL_MS * 2 ** failures, MAX_WAIT_MS))
    }

    const onVisibility = () => {
      if (!due || document.visibilityState === 'hidden') return
      due = false
      void poll()
    }

    update({ stopped: false, error: null })
    document.addEventListener('visibilitychange', onVisibility)
    void poll()
    return () => {
      live = false
      clearTimeout(timer)
      document.removeEventListener('visibilitychange', onVisibility)
    }
  }, [enabled, run, sessionKey])

  const retry = useCallback(() => setRun((n) => n + 1), [])
  // Nothing held for an earlier session is returned, not even for the render before the restart.
  const visible = held.sessionKey === sessionKey ? held : fresh(sessionKey)
  return { data: visible.data, error: visible.error, stopped: visible.stopped, retry }
}
