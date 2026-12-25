import type { ReactNode } from 'react'
import type { ResourceState } from '../api/useResource'
import { ErrorMessage } from './ErrorMessage'
import { TableSkeleton } from './TableSkeleton'

interface Props {
  state: ResourceState
  error?: unknown
  onRetry: () => void
  emptyPrompt: ReactNode
  children: ReactNode
}

/** Renders the matching view for a resource state: skeleton rows, the empty prompt, the error
 *  with Retry, or the content. */
export function DataRegion({ state, error, onRetry, emptyPrompt, children }: Props) {
  if (state === 'loading' || state === 'idle') return <TableSkeleton />
  if (state === 'error') return <ErrorMessage error={error} onRetry={onRetry} />
  if (state === 'empty') return <>{emptyPrompt}</>
  return <>{children}</>
}
