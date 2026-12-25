import type { components } from '../api/schema'

type Reason = components['schemas']['AttentionReason']
type StepKind = components['schemas']['MilestoneView']['kind']

export const STEP_NAMES: Record<StepKind, string> = {
  'material-ready': 'Material ready',
  'production-done': 'Production finished',
  'inspection-done': 'Inspection passed',
}

const days = (count: number | null) => (count === 1 ? '1 day' : `${count ?? 0} days`)
const step = (kind: string | null) => STEP_NAMES[kind as StepKind] ?? kind

/** One reason in words. The backend decided it and counted the days; nothing is worked out here. */
export function reasonText({ kind, subject, days: count, quantity }: Reason): string {
  const texts: Record<Reason['kind'], string> = {
    'dispatch-overdue': `Not fully dispatched, ${days(count)} past the promised date`,
    'delivery-unconfirmed': `Dispatched, but no delivery is recorded ${days(count)} past the promised date`,
    'milestone-overdue': `${step(subject)}: planned date passed ${days(count)} ago`,
    'milestone-after-due': `${step(subject)}: planned ${days(count)} after the promised date`,
    'material-short': `${subject} is short by ${quantity}, counting stock and linked supplier orders`,
    'supply-overdue': `Supplier order ${subject} is ${days(count)} overdue`,
    'supply-late': `Supplier order ${subject} is expected ${days(count)} after the material is needed`,
    'capacity-short': `${subject} lacks ${quantity} hours for all the work promised by this date`,
  }
  return texts[kind]
}
