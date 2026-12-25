import type { Centre, Signals } from './types'

export const ago = (days: number) =>
  days === 0 ? 'today' : days === 1 ? 'yesterday' : `${days} days ago`

export const withUnit = (quantity: string, unit: string | null) =>
  unit ? `${quantity} ${unit}` : quantity

export const hoursText = (hours: string) => (hours === '1' ? '1 hour' : `${hours} hours`)

/** How many orders and rows could not be checked. */
export function uncheckedCount(unknowns: Signals['unknowns']): number {
  return Object.values(unknowns).reduce((sum, list) => sum + list.length, 0)
}

export const itemName = ({ item, unit }: { item: string; unit: string | null }) =>
  unit ? `${item} (${unit})` : item

/** "Works 10 hours a day, Monday to Saturday", or null while nobody has said. */
export function hoursLine({ hoursPerDay, daysPerWeek }: Centre): string | null {
  if (!hoursPerDay) return null
  return `Works ${hoursPerDay} hours a day, ${WEEKS[daysPerWeek ?? 0] ?? `${daysPerWeek ?? 0} days a week`}`
}

export const WEEKS: Record<number, string> = {
  5: 'Monday to Friday',
  6: 'Monday to Saturday',
  7: 'every day',
}
