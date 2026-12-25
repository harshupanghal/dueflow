import { useState } from 'react'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import type { Signals } from './types'

/** Stock and capacity. Every import answers with the whole page, so it replaces the loaded one. */
export function useSignals() {
  const { state, data, error, reload } = useResource(() => api.get<Signals>('/v1/signals'), [])
  const [changed, setSignals] = useState<Signals | null>(null)
  return { state, signals: data && (changed ?? data), error, reload, setSignals }
}
