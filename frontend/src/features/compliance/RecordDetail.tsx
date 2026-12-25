import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Link from '@mui/material/Link'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { count } from '../../components/count'
import { QuietButton } from '../../components/QuietButton'
import { standingLabel } from '../../components/recordWords'
import { StatusChip } from '../../components/StatusChip'
import { CopyForm } from './CopyForm'
import type { RecordCopy, RecordList, RequiredRecord } from './types'
import { validity } from './words'

interface Props {
  record: RequiredRecord
  onChanged: (records: RecordList) => void
}

/** One required record: whether it is in force, its copies, and what a person can do with it. */
export function RecordDetail({ record, onChanged }: Props) {
  const [adding, setAdding] = useState(false)
  const [removing, setRemoving] = useState<RecordCopy | 'record' | null>(null)
  const endless = record.status === 'valid' && record.on === null
  const copy = removing !== 'record' ? removing : null

  return (
    <div data-testid="record-detail">
      <StatusChip {...standingLabel(record)} />
      {!endless && (
        <Typography variant="body2" color="textSecondary" sx={{ mt: 2 }}>
          Reminder {count(record.remindDays, 'day')} before it ends
        </Typography>
      )}
      <Typography variant="subtitle1" component="h3" sx={{ mt: 7, mb: 1 }}>
        Copies
      </Typography>
      {record.copies.length === 0 && (
        <Typography variant="body2" color="textSecondary">
          No copy yet. Add the file and the dates written on it.
        </Typography>
      )}
      <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
        {record.copies.map((c) => (
          <Box
            component="li"
            key={c.copyId}
            data-testid="record-copy"
            sx={{
              display: 'flex',
              alignItems: 'center',
              gap: 3,
              py: 3,
              borderBottom: 1,
              borderColor: 'divider',
            }}
          >
            <Typography variant="body2" sx={{ flexGrow: 1, minWidth: 0, overflowWrap: 'anywhere' }}>
              <Link href={`/v1/compliance/copies/${c.copyId}/file`} download>
                {c.fileName}
              </Link>
              {c.number && `, number ${c.number}`}, {validity(c)}
            </Typography>
            <QuietButton
              aria-label={`Remove ${c.fileName}`}
              data-testid="copy-remove"
              onClick={() => setRemoving(c)}
            >
              Remove
            </QuietButton>
          </Box>
        ))}
      </Box>
      {adding ? (
        <Box sx={{ mt: 5 }}>
          <CopyForm
            record={record}
            onSaved={(records) => {
              setAdding(false)
              onChanged(records)
            }}
            onCancel={() => setAdding(false)}
          />
        </Box>
      ) : (
        <Button
          variant="contained"
          aria-label={`Add a copy of ${record.name}`}
          data-testid="copy-add"
          onClick={() => setAdding(true)}
          sx={{ mt: 5 }}
        >
          {record.copies.length ? 'Add a newer copy' : 'Add a copy'}
        </Button>
      )}
      <Box sx={{ mt: 10, ml: -2 }}>
        <QuietButton
          aria-label={`Take ${record.name} off the list`}
          data-testid="record-remove"
          onClick={() => setRemoving('record')}
        >
          Take this record off the list
        </QuietButton>
      </Box>
      <ConfirmDialog
        open={removing !== null}
        title={copy ? 'Remove this copy?' : 'Take this record off the list?'}
        effect={
          copy
            ? `${copy.fileName} will be deleted and cannot be brought back.`
            : `${record.name} will no longer be followed. Its files here are deleted and cannot be brought back.`
        }
        confirmLabel={copy ? 'Remove copy' : 'Take off the list'}
        onConfirm={async () => {
          const path = copy ? `copies/${copy.copyId}` : `records/${record.requiredId}`
          onChanged(await api.del<RecordList>(`/v1/compliance/${path}`))
        }}
        onClose={() => setRemoving(null)}
      />
    </div>
  )
}
