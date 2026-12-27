import Typography from '@mui/material/Typography'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { count } from '../../components/count'
import { DataRegion } from '../../components/DataRegion'
import { DataTable } from '../../components/DataTable'
import { EmptyState } from '../../components/EmptyState'
import { money } from '../../components/money'
import { Detail } from '../../components/RowLink'
import type { Column } from '../../components/useRows'
import { MonthChart } from './MonthChart'
import type { Month, Trends } from './types'
import { monthName } from './words'

const late = (missed: number, due: number) => (due === 0 ? 'None due' : `${missed} of ${due} late`)

const COLUMNS: Column<Month>[] = [
  { id: 'month', header: 'Month', cell: (m) => monthName(m.month, 'long') },
  {
    id: 'invoiced',
    header: 'Invoiced',
    right: true,
    cell: (m) => (
      <>
        {money(m.invoiced)}
        {m.invoices > 0 && <Detail>{count(m.invoices, 'invoice')}</Detail>}
      </>
    ),
  },
  { id: 'received', header: 'Received', right: true, cell: (m) => money(m.received) },
  {
    id: 'supplier',
    header: 'Supplier orders due',
    cell: (m) => late(m.supplierLate, m.supplierDue),
  },
  {
    id: 'dispatch',
    header: 'Customer orders due',
    cell: (m) => late(m.dispatchLate, m.dispatchDue),
  },
]

/** The last twelve months side by side: money in and out of the invoices, and what came late. */
export function TrendsPanel() {
  const { state, data, error, reload } = useResource(
    () => api.get<Trends>('/v1/insights/trends'),
    [],
  )
  return (
    <section aria-label="Month by month">
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {data && <Months trends={data} />}
      </DataRegion>
    </section>
  )
}

function Months({ trends }: { trends: Trends }) {
  const { months, undatedInvoices } = trends
  const money = months.some((m) => Number(m.invoiced) > 0 || Number(m.received) > 0)
  const due = months.some((m) => m.supplierDue + m.dispatchDue > 0)
  if (!money && !due)
    return (
      <EmptyState
        icon="overview"
        testId="months-none"
        title="Nothing dated in the last twelve months."
        hint="Months fill as invoices are confirmed, statements are added and orders come due."
      />
    )
  return (
    <>
      {money && <MonthChart months={months} />}
      <DataTable
        label="Month by month"
        rows={[...months].reverse()}
        columns={COLUMNS}
        rowKey={(m) => m.month}
        rowTestId="month"
      />
      <Typography variant="body2" color="textSecondary" sx={{ mt: 4, maxWidth: '75ch' }}>
        Invoices count in the month of their date, receipts in the month the bank had them and only
        when linked to a case. An order counts in the month it was due.
        {undatedInvoices > 0 &&
          ` ${count(undatedInvoices, 'case')} without a confirmed total or date ${undatedInvoices === 1 ? 'is' : 'are'} left out.`}
      </Typography>
    </>
  )
}
