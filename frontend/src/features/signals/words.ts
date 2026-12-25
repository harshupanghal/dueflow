import type { Signals } from './types'
export const ago = (days: number) =>
  days === 0 ? 'today' : days === 1 ? 'yesterday' : `${days} days ago`

export const withUnit = (quantity: string, unit: string | null) =>
  unit ? `${quantity} ${unit}` : quantity

export const hoursText = (hours: string) => (hours === '1' ? '1 hour' : `${hours} hours`)

/** How many orders and rows could not be checked. */
export function uncheckedCount(unknowns: Signals['unknowns']): number {
  return Object.values(unknowns).reduce((sum, list) => sum + list.length, 0)
}
