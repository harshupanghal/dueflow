import Typography from '@mui/material/Typography'
import type { ComponentProps } from 'react'
import { ErrorLine } from '../../components/Field'
import { LineFileForm } from '../../components/LineFileForm'
import { DraftLines } from './DraftLines'
import { PRICED_LINES_HINT } from './types'
import { useLineDraft } from './useLineDraft'

type FormProps<T> = ComponentProps<typeof LineFileForm<T>>
type Props<T> = Omit<FormProps<T>, 'fileHint' | 'onFile' | 'checked' | 'reading' | 'waiting'>

/** Terms plus priced lines, from a CSV or from a PDF or scan whose lines are checked first. */
export function PricedLinesForm<T>({ saveLabel, ...rest }: Props<T>) {
  const { draft, rows, error, reading, waiting, read, change, remove, checked } = useLineDraft()
  return (
    <LineFileForm<T>
      {...rest}
      fileHint={PRICED_LINES_HINT}
      saveLabel={draft ? `Lines checked: ${saveLabel.toLowerCase()}` : saveLabel}
      onFile={(file) => void read(file)}
      checked={checked}
      waiting={waiting}
      reading={
        <>
          {reading && (
            <Typography variant="body2" role="status">
              Reading the lines. A scan takes a few seconds a page.
            </Typography>
          )}
          <ErrorLine message={error} />
          {draft && <DraftLines draft={draft} rows={rows} onChange={change} onRemove={remove} />}
        </>
      }
    />
  )
}
