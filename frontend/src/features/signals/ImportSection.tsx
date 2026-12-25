import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { Field } from '../../components/Field'
import { LineFileForm } from '../../components/LineFileForm'
import type { ImportInfo, Signals } from './types'
import { ago } from './words'

interface Props {
  kind: 'stock' | 'work'
  title: string
  list: string // what the file is called in a sentence: "stock count"
  dateLabel: string
  fileHint: string
  imported: ImportInfo | null
  onChanged: (signals: Signals) => void
  children: ReactNode
}

/** One part of the page: what was imported last, a way to import a newer one, and what it shows. */
export function ImportSection(props: Props) {
  const { kind, title, list, imported } = props
  const [importing, setImporting] = useState(false)
  return (
    <section aria-labelledby={`${kind}-title`}>
      <Stack
        direction="row"
        spacing={2}
        useFlexGap
        sx={{ alignItems: 'center', flexWrap: 'wrap', mb: 2 }}
      >
        <Typography id={`${kind}-title`} variant="h6" component="h2" sx={{ flexGrow: 1 }}>
          {title}
        </Typography>
        {!importing && (
          <Button variant="outlined" data-testid={`${kind}-add`} onClick={() => setImporting(true)}>
            {imported ? `Import a newer ${list}` : `Import a ${list}`}
          </Button>
        )}
      </Stack>
      {importing && (
        <LineFileForm<Signals>
          label={`Import a ${list}`}
          path={`/v1/signals/${kind}`}
          testId={kind}
          fileLabel="CSV file"
          fileHint={props.fileHint}
          saveLabel="Import"
          onSaved={(signals) => {
            setImporting(false)
            props.onChanged(signals)
          }}
          onCancel={() => setImporting(false)}
        >
          <Field label={props.dateLabel} name="asOf" type="date" testId={`${kind}-date`} required />
        </LineFileForm>
      )}
      <Typography
        variant="body2"
        color="text.secondary"
        sx={{ mb: 3 }}
        data-testid={`${kind}-source`}
      >
        {imported
          ? `From ${imported.fileName}, true on ${imported.asOf} (${ago(imported.ageDays)}).`
          : `No ${list} imported yet.`}
      </Typography>
      {props.children}
    </section>
  )
}
