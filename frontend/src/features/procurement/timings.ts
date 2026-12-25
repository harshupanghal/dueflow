import type { Delivery } from './types'

export const TIMINGS: Delivery['timing'][] = ['on-time', 'late', 'overdue', 'due', 'no-date']

export const TIMING_LABELS: Record<Delivery['timing'], string> = {
  'on-time': 'On time',
  late: 'Late',
  overdue: 'Overdue',
  due: 'Not due yet',
  'no-date': 'No date quoted',
}
