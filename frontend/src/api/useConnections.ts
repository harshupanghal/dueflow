import type { components } from './schema'
import { api } from './client'
import { useResource } from './useResource'

export type Connections = components['schemas']['ConnectionsView']
export type Connection = Connections['connections'][number]
export type ConnectionKind = Connection['kind']

/** The outside accounts of this workspace. While they load, or when they cannot be read, none is
 *  offered: a page works without them. */
export function useConnections() {
  const { state, data, error, reload } = useResource(
    () => api.get<Connections>('/v1/connections'),
    [],
  )
  return {
    state,
    data,
    error,
    reload,
    has: (kind: ConnectionKind) => data?.connections.some((c) => c.kind === kind) ?? false,
  }
}
