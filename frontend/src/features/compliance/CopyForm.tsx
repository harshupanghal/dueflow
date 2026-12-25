import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import Stack from '@mui/material/Stack'
import { Field } from '../../components/Field'
import { LineFileForm } from '../../components/LineFileForm'
import type { RecordList, RequiredRecord } from './types'

interface Props {
  record: RequiredRecord
  onSaved: (records: RecordList) => void
  onCancel: () => void
}

/** One copy with the dates a person reads on it. Dates left empty are shown as not recorded. */
export function CopyForm({ record, onSaved, onCancel }: Props) {
  return (
    <LineFileForm<RecordList>
      label={`Add a copy of ${record.name}`}
      path={`/v1/compliance/records/${record.requiredId}/copies`}
      testId="copy"
      fileLabel="File"
      fileHint="A PDF, PNG or JPEG file up to 10 MB."
      saveLabel="Add copy"
      onSaved={onSaved}
      onCancel={onCancel}
    >
      <Field label="Number on the document" name="number" testId="copy-number" />
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
        <Field label="Valid from" name="validFrom" type="date" testId="copy-from" />
        <Field label="Valid until" name="expiresOn" type="date" testId="copy-until" />
      </Stack>
      <FormControlLabel
        control={<Checkbox name="noExpiry" value="true" data-testid="copy-no-expiry" />}
        label="It has no end date"
      />
    </LineFileForm>
  )
}
