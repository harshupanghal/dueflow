import type { ChipKind } from '../theme/tokens'
import { StatusChip } from './StatusChip'

const KINDS: Record<string, ChipKind> = {
  'values-review': 'warning',
  'ready-for-checks': 'info',
  'checks-complete': 'info',
  'awaiting-approval': 'warning',
  sent: 'success',
  accepted: 'success',
}

/** A case state in words, as the backend names it. */
export function stateName(state: string): string {
  const words = state.replace(/-/g, ' ')
  return words.charAt(0).toUpperCase() + words.slice(1)
}

export function StateChip({ state }: { state: string }) {
  return <StatusChip kind={KINDS[state] ?? 'neutral'} label={stateName(state)} />
}
