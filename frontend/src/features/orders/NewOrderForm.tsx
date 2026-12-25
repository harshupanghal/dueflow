import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import type { Buyer } from '../../api/types'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { Field } from '../../components/Field'
import { LineFileForm } from '../../components/LineFileForm'
import type { SalesOrder } from './types'

interface Props {
  onSaved: (order: SalesOrder) => void
  onCancel: () => void
}

/** One customer order: who ordered and when are typed, the lines come from the CSV file. */
export function NewOrderForm({ onSaved, onCancel }: Props) {
  const buyers = useResource(() => api.get<{ items: Buyer[] }>('/v1/buyers'), [])
  return (
    <DataRegion
      state={buyers.state}
      error={buyers.error}
      onRetry={buyers.reload}
      emptyPrompt={
        <Typography data-testid="order-no-buyers">
          Add the buyer on the <Link to="/cases">Cases page</Link> first.
        </Typography>
      }
    >
      <LineFileForm
        label="Add a customer order"
        path="/v1/orders"
        testId="sales-order"
        fileLabel="Order lines (CSV)"
        fileHint="The first row names the columns: item and quantity. Description and unit are read when present."
        saveLabel="Add order"
        onSaved={onSaved}
        onCancel={onCancel}
      >
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
          <Field select label="Buyer" name="buyerId" testId="sales-order-buyer" required>
            <option value="">Choose a buyer</option>
            {buyers.data?.items.map((b) => (
              <option key={b.buyerId} value={b.buyerId}>
                {b.name}
              </option>
            ))}
          </Field>
          <Field
            label="Buyer's order number"
            name="reference"
            testId="sales-order-reference"
            required
          />
        </Stack>
        <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
          <Field
            label="Order date"
            name="orderedOn"
            type="date"
            testId="sales-order-date"
            required
          />
          <Field
            label="Promised by (if agreed)"
            name="dueOn"
            type="date"
            testId="sales-order-due"
          />
        </Stack>
      </LineFileForm>
    </DataRegion>
  )
}
