import { useState } from 'react'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import type { Patterns, PeriodName } from './types'

/** What the recorded history of a period shows; read once and shared by the parts that use it. */
export function usePatterns() {
  const [period, setPeriod] = useState<PeriodName>('all')
  const resource = useResource(
    () => api.get<Patterns>(`/v1/insights/patterns?period=${period}`),
    [period],
  )
  return { ...resource, period, setPeriod }
}
