import { Detail } from '../../components/RowLink'
import { StackBar } from '../../components/StackBar'
import { StatusChip } from '../../components/StatusChip'
import type { Column } from '../../components/useRows'
import { series } from '../../theme/tokens'
import type { Sample, SampleRow } from './samples'

/** The same shape for every sample list: what, how it stands, why, and the figure. */
export const sampleColumns = (sample: Sample): Column<SampleRow>[] => [
  {
    id: 'name',
    header: 'Name',
    width: '28%',
    cell: (r) => (
      <>
        <strong>{r.name}</strong>
        <Detail>{r.detail}</Detail>
      </>
    ),
  },
  {
    id: 'status',
    header: 'Status',
    width: '18%',
    cell: (r) => <StatusChip kind={r.kind} label={r.status} />,
  },
  {
    id: 'why',
    header: sample.why,
    cell: (r) =>
      r.bar ? (
        <StackBar
          parts={[
            { label: 'In stock', value: r.bar[0], color: series.held },
            { label: 'Coming', value: r.bar[1], color: series.coming },
            { label: 'Short', value: r.bar[2], color: series.short },
          ]}
        />
      ) : (
        r.why
      ),
  },
  { id: 'figure', header: sample.figure, right: true, width: '16%', cell: (r) => r.figure },
]
