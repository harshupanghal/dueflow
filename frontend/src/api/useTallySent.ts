import type { components } from './schema'
import { api } from './client'
import { useResource } from './useResource'

export type TallySent = components['schemas']['TallySent']

/** What the program beside Tally sent last, waiting to be used. */
export function useTallySent() {
  return useResource(() => api.get<TallySent>('/v1/connections/tally/sent'), [])
}
