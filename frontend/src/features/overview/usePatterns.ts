import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import type { Patterns } from './types'

/** What the recorded history shows; read once and shared by the parts of the page that use it. */
export function usePatterns() {
  return useResource(() => api.get<Patterns>('/v1/insights/patterns'), [])
}
