import Button from '@mui/material/Button'
import { useState } from 'react'
import { EmptyState } from '../../components/EmptyState'
import { Field } from '../../components/Field'
import { LineFileForm } from '../../components/LineFileForm'
import { MaterialsTable } from './MaterialsTable'
import type { SalesOrder, SectionProps } from './types'
import { SectionHeader } from '../../components/SectionHeader'
import { SidePanel } from '../../components/SidePanel'

/** The material the order needs, from the latest list a person imported. */
export function MaterialsSection({ order, onChanged }: SectionProps) {
  const [importing, setImporting] = useState(false)
  const { materials } = order
  return (
    <section aria-labelledby="materials-title">
      <SectionHeader
        id="materials-title"
        underTab
        hint="What the order needs, against what is in stock or coming."
        title="Material"
        action={
          <Button variant="outlined" data-testid="materials-add" onClick={() => setImporting(true)}>
            {materials ? 'Import a newer list' : 'Import a material list'}
          </Button>
        }
      />
      <SidePanel
        open={importing}
        title="Import a material list"
        onClose={() => setImporting(false)}
      >
        <LineFileForm<SalesOrder>
          label="Import a material list"
          path={`/v1/orders/${order.salesOrderId}/materials`}
          testId="materials"
          fileLabel="Material list (CSV)"
          fileHint="The first row names the columns: item, needed and available. Description and unit are read when present."
          saveLabel="Import list"
          onSaved={(changed) => {
            setImporting(false)
            onChanged(changed)
          }}
          onCancel={() => setImporting(false)}
        >
          <Field
            label="Stock counted on"
            name="asOf"
            type="date"
            testId="materials-date"
            required
            helperText="Goods received up to this date are taken to be in the list already."
          />
        </LineFileForm>
      </SidePanel>
      {!materials && (
        <EmptyState
          icon="stock"
          title="No material list yet."
          hint="Import what the order needs and what is in stock to see what is short."
        />
      )}
      {materials && <MaterialsTable materials={materials} />}
    </section>
  )
}
