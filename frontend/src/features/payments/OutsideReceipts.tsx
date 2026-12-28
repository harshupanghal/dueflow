import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import type { components } from '../../api/schema'
import { useAction } from '../../api/useAction'
import { useResource } from '../../api/useResource'
import { count } from '../../components/count'
import { DataRegion } from '../../components/DataRegion'
import { ErrorLine, Field } from '../../components/Field'
import { money } from '../../components/money'
import { PickList } from '../../components/PickList'

type Receipts = components['schemas']['OutsideReceipts']
type Receipt = Receipts['receipts'][number]

interface Props {
  kind: 'zoho' | 'razorpay'
  /** What the chosen month is about: when it was paid, or when it was settled. */
  monthLabel: string
  onAdded: (statementId: string) => void
}

const MAYBE = 'A receipt of this amount is here from about that day. It may be the same money.'

const pick = (r: Receipt) => ({
  id: r.receiptId,
  title: `₹${money(r.amount)}${r.party && `, ${r.party}`}`,
  detail: `${r.date}${r.direction === 'debit' ? ', paid back' : ''}. ${r.reference}`,
  blocked: r.state === 'added' ? 'Here already.' : null,
  warning: r.state === 'maybe' ? MAYBE : null,
})

/** Money received according to an outside account; the chosen receipts are compared with cases. */
export function OutsideReceipts({ kind, monthLabel, onAdded }: Props) {
  const thisMonth = new Date().toLocaleDateString('en-CA').slice(0, 7)
  const [month, setMonth] = useState(thisMonth)
  const path = `/v1/connections/${kind}/receipts`
  const { state, data, error, reload } = useResource(
    () => api.get<Receipts>(`${path}?month=${month}`),
    [path, month],
  )
  const adding = useAction()

  async function add(receiptIds: string[]) {
    const done = await adding.run(() =>
      api.post<{ statementId: string }>(path, { month, receiptIds }),
    )
    if (done) onAdded(done.statementId)
  }

  return (
    <>
      <Field
        label={monthLabel}
        type="month"
        testId="receipts-month"
        value={month}
        slotProps={{
          htmlInput: { 'data-testid': 'receipts-month', max: thisMonth },
          inputLabel: { shrink: true },
        }}
        onChange={(e) => e.target.value && setMonth(e.target.value)}
      />
      <Typography variant="body2" color="textSecondary" sx={{ my: 3 }}>
        Add a receipt from one place only. If it also comes with a bank statement, it counts twice.
      </Typography>
      <ErrorLine message={adding.error} />
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {data && (data.leftOut > 0 || !data.complete) && (
          <Typography variant="body2" role="note" sx={{ mb: 3, color: 'warning.main' }}>
            {data.leftOut > 0 &&
              `${count(data.leftOut, 'row')} left out: not a receipt in rupees. `}
            {!data.complete && 'This account has more than could be read, so some may be missing.'}
          </Typography>
        )}
        <PickList
          key={month}
          label="Receipts"
          items={(data?.receipts ?? []).map(pick)}
          more={false}
          searchHint="Amount or name"
          most={500}
          busy={adding.busy}
          testId="receipt"
          action={(n) => (n ? `Add ${count(n, 'receipt')}` : 'Add receipts')}
          onChosen={(ids) => void add(ids)}
        />
      </DataRegion>
    </>
  )
}
