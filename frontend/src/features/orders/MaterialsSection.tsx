import Button from '@mui/material/Button'
import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { Field } from '../../components/Field'
import { LineFileForm } from '../../components/LineFileForm'
import { StatusChip } from '../../components/StatusChip'
import type { ChipKind } from '../../theme/tokens'
import type { Material, SalesOrder, SectionProps } from './types'
import { SectionHeader } from '../../components/SectionHeader'

const STATUSES: Record<Material['status'], [ChipKind, string]> = {
  ready: ['success', 'In hand'],
  coming: ['info', 'Coming'],
  short: ['danger', 'Short'],
}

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
          !importing && (
            <Button
              variant="outlined"
              data-testid="materials-add"
              onClick={() => setImporting(true)}
            >
              {materials ? 'Import a newer list' : 'Import a material list'}
            </Button>
          )
        }
      />
      {importing && (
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
      )}
      {!materials && !importing && (
        <Typography color="textSecondary">
          Import what the order needs and what is in stock to see what is short.
        </Typography>
      )}
      {materials && <MaterialsTable materials={materials} />}
    </section>
  )
}

function MaterialsTable({ materials }: { materials: NonNullable<SalesOrder['materials']> }) {
  return (
    <>
      <Typography variant="body2" color="textSecondary" sx={{ mb: 2 }}>
        Needs from {materials.fileName}, counted {materials.asOf}. Stock, deliveries since and what
        linked supplier orders still owe are shared with other orders, the earliest promise first.
        Item code and unit must match.
      </Typography>
      {materials.settledOn && (
        <Typography sx={{ mb: 2 }} data-testid="materials-settled">
          Material was recorded as ready or used on {materials.settledOn}, so shortages in this
          older list are not raised above.
        </Typography>
      )}
      <TableContainer>
        <Table size="small" aria-label="Material needed">
          <TableHead>
            <TableRow>
              <TableCell>Item</TableCell>
              <TableCell>Unit</TableCell>
              <TableCell align="right">Needed</TableCell>
              <TableCell align="right">From stock</TableCell>
              <TableCell align="right">Received since</TableCell>
              <TableCell align="right">Still coming</TableCell>
              <TableCell align="right">Short</TableCell>
              <TableCell>Status</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {materials.items.map((m) => (
              <TableRow
                key={m.item}
                title={`${materials.fileName}, row ${m.fileRow}`}
                data-testid="material-row"
              >
                <TableCell>{m.item}</TableCell>
                <TableCell>{m.unit ?? '—'}</TableCell>
                <TableCell align="right">{m.needed}</TableCell>
                <TableCell align="right">
                  {m.available}
                  <Typography variant="caption" component="div" color="textSecondary">
                    {m.counted === null ? 'from this list' : `of ${m.counted} counted`}
                  </Typography>
                </TableCell>
                <TableCell align="right">{m.arrived}</TableCell>
                <TableCell align="right">{m.coming}</TableCell>
                <TableCell align="right">{m.short}</TableCell>
                <TableCell>
                  <StatusChip kind={STATUSES[m.status][0]} label={STATUSES[m.status][1]} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </>
  )
}
