import type { ReactNode } from 'react'
import { DataRegion } from '../../components/DataRegion'
import type { Patterns } from './types'
import type { usePatterns } from './usePatterns'

interface Props {
  patterns: ReturnType<typeof usePatterns>
  children: (patterns: Patterns) => ReactNode
}

/** One view of the recorded history, once it is read. */
export function PatternsRegion({ patterns, children }: Props) {
  const { state, data, error, reload } = patterns
  return (
    <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
      {data && children(data)}
    </DataRegion>
  )
}
