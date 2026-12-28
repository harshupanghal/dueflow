import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Field } from '../../components/Field'
import { LineFileForm } from '../../components/LineFileForm'
import type { ImportInfo, Signals } from './types'
import { ago } from './words'
import { SectionHeader } from '../../components/SectionHeader'
import { SidePanel } from '../../components/SidePanel'

interface Props {
  kind: 'stock' | 'work'
  title: string
  list: string // what the file is called in a sentence: "stock count"
  dateLabel: string
  fileHint: string
  imported: ImportInfo | null
  onChanged: (signals: Signals) => void
  /** Another way to bring it in, beside the file. */
  otherWay?: ReactNode
  children: ReactNode
}

/** One part of the page: what was imported last, a way to import a newer one, and what it shows. */
export function ImportSection(props: Props) {
  const { kind, title, list, imported } = props
  const [importing, setImporting] = useState(false)
  return (
    <section aria-labelledby={`${kind}-title`}>
      <SectionHeader
        underTab
        hint={
          <span data-testid={`${kind}-source`}>
            {imported
              ? `From ${imported.fileName}, true on ${imported.asOf} (${ago(imported.ageDays)}).`
              : `No ${list} imported yet.`}
          </span>
        }
        id={`${kind}-title`}
        title={title}
        action={
          <Stack direction="row" spacing={2} useFlexGap sx={{ flexWrap: 'wrap' }}>
            {props.otherWay}
            <Button
              variant="outlined"
              data-testid={`${kind}-add`}
              onClick={() => setImporting(true)}
            >
              {imported ? `Import a newer ${list}` : `Import a ${list}`}
            </Button>
          </Stack>
        }
      />
      <SidePanel open={importing} title={`Import a ${list}`} onClose={() => setImporting(false)}>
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
        <Typography variant="body2" color="textSecondary" sx={{ mt: 6 }}>
          Kept in a Google Sheet? <Link to="/settings?part=sources">Link it under Settings</Link>{' '}
          and press Refresh instead.
        </Typography>
      </SidePanel>
      {props.children}
    </section>
  )
}
