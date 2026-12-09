import { useCallback, useState } from 'react'
import { errorText } from './client'

/** Runs one request at a time: `busy` disables the buttons, a failure leaves a plain `error` and
 *  the caller keeps whatever the person typed. */
export function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const run = useCallback(async <T>(work: () => Promise<T>): Promise<T | undefined> => {
    setBusy(true)
    setError(null)
    try {
      return await work()
    } catch (e) {
      setError(errorText(e))
      return undefined
    } finally {
      setBusy(false)
    }
  }, [])

  return { busy, error, run, clear: () => setError(null) }
}
