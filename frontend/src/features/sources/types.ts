import type { components } from '../../api/schema'

export type Sources = components['schemas']['SourcesView']
export type Source = components['schemas']['Source']
export type SourceKind = components['schemas']['SourceBody']['kind']

/** What a sheet can fill, the page that shows it, and the columns it needs. */
export const KINDS: Record<SourceKind, { label: string; to: string; columns: string }> = {
  stock: {
    label: 'Stock count',
    to: '/stock?part=material',
    columns: 'item, unit and qty. A location column is optional.',
  },
  work: {
    label: 'Work hours',
    to: '/stock?part=capacity',
    columns: 'order no, work centre and hours.',
  },
}
