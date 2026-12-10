import Box from '@mui/material/Box'
import Skeleton from '@mui/material/Skeleton'
import type { ReactNode } from 'react'
import type { ResourceState } from '../api/useResource'
import { ErrorMessage } from './ErrorMessage'

interface Props {
  state: ResourceState
  error?: unknown
  onRetry: () => void
  emptyPrompt: ReactNode
  children: ReactNode
}

const SKELETON_ROWS = 3

/** Renders the matching view for a resource state: skeleton rows, the empty prompt, the error
 *  with Retry, or the content. */
export function DataRegion({ state, error, onRetry, emptyPrompt, children }: Props) {
  if (state === 'loading' || state === 'idle')
    return (
      <Box role="status" aria-busy="true" aria-label="Loading" data-testid="data-loading">
        {Array.from({ length: SKELETON_ROWS }, (_, i) => (
          <Skeleton key={i} variant="text" height={32} />
        ))}
      </Box>
    )
  if (state === 'error') return <ErrorMessage error={error} onRetry={onRetry} />
  if (state === 'empty') return <>{emptyPrompt}</>
  return <>{children}</>
}
