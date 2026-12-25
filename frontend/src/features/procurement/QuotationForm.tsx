import Stack from '@mui/material/Stack'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { Field } from '../../components/Field'
import { LineFileForm } from '../../components/LineFileForm'
import { PRICED_LINES_HINT } from './types'
import type { Purchase, VendorList } from './types'

interface Props {
  purchaseId: string
  onSaved: (purchase: Purchase) => void
  onCancel: () => void
}

const VENDOR_NAMES = 'quotation-vendor-names'

/** One supplier's quotation: the terms are typed, the lines come from the CSV file. Terms left
 *  blank are shown as not stated, never counted as zero. */
export function QuotationForm({ purchaseId, onSaved, onCancel }: Props) {
  const { data: vendors } = useResource(() => api.get<VendorList>('/v1/procurement/vendors'), [])
  return (
    <LineFileForm
      label="Add a quotation"
      path={`/v1/procurement/purchases/${purchaseId}/quotations`}
      testId="quotation"
      fileLabel="Quotation lines (CSV)"
      fileHint={PRICED_LINES_HINT}
      saveLabel="Add quotation"
      onSaved={onSaved}
      onCancel={onCancel}
    >
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
        <Field
          label="Supplier"
          name="vendorName"
          testId="quotation-vendor"
          required
          slotProps={{ htmlInput: { 'data-testid': 'quotation-vendor', list: VENDOR_NAMES } }}
        />
        <datalist id={VENDOR_NAMES}>
          {vendors?.items.map((v) => (
            <option key={v.vendorId} value={v.name} />
          ))}
        </datalist>
        <Field label="Quotation number" name="reference" testId="quotation-reference" required />
      </Stack>
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
        <Field
          label="Quotation date"
          name="quotedOn"
          type="date"
          testId="quotation-date"
          required
        />
        <Field
          label="Valid until (if stated)"
          name="validUntil"
          type="date"
          testId="quotation-valid-until"
        />
      </Stack>
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
        <Field
          label="Freight and other charges (if stated)"
          name="freight"
          testId="quotation-freight"
          helperText="Enter 0 if delivery is included"
        />
        <Field
          label="Delivery in days (if stated)"
          name="deliveryDays"
          testId="quotation-delivery"
        />
      </Stack>
    </LineFileForm>
  )
}
