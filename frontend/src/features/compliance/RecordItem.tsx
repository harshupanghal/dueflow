import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Link from '@mui/material/Link'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { QuietButton } from '../../components/QuietButton'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { StatusChip } from '../../components/StatusChip'
import { CopyForm } from './CopyForm'
import type { RecordCopy, RecordList, RequiredRecord } from './types'
import { count } from '../../components/count'
import { standingLabel } from '../../components/recordWords'
import { validity } from './words'

interface Props {
  record: RequiredRecord
  onChanged: (records: RecordList) => void
}

/** One required record: whether it is in force, its copies, and what a person can do with it. */
export function RecordItem({ record, onChanged }: Props) {
  const [adding, setAdding] = useState(false)
  const [removing, setRemoving] = useState<RecordCopy | 'record' | null>(null)
  const endless = record.status === 'valid' && record.on === null
  const copy = removing !== 'record' ? removing : null

  return (
    <Box
      component="li"
      data-testid="record-item"
      sx={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: 3,
        py: 4,
        borderTop: 1,
        borderColor: 'divider',
      }}
    >
      <Box sx={{ flex: '1 1 360px', minWidth: 0 }}>
        <Stack
          direction="row"
          spacing={2}
          useFlexGap
          sx={{ alignItems: 'center', flexWrap: 'wrap' }}
        >
          <Typography component="h3" sx={{ fontWeight: 600 }}>
            {record.name}
          </Typography>
          {record.vendorName && (
            <Typography color="textSecondary">of {record.vendorName}</Typography>
          )}
          <StatusChip {...standingLabel(record)} />
        </Stack>
        {!endless && (
          <Typography variant="body2" color="textSecondary">
            Reminder {count(record.remindDays, 'day')} before it ends
          </Typography>
        )}
        {record.copies.map((c) => (
          <Typography key={c.copyId} variant="body2" data-testid="record-copy" sx={{ mt: 1 }}>
            <Link href={`/v1/compliance/copies/${c.copyId}/file`} download>
              {c.fileName}
            </Link>
            {c.number && `, number ${c.number}`}, {validity(c)}{' '}
            <QuietButton
              aria-label={`Remove ${c.fileName}`}
              data-testid="copy-remove"
              onClick={() => setRemoving(c)}
            >
              Remove
            </QuietButton>
          </Typography>
        ))}
      </Box>
      {adding ? (
        <Box sx={{ width: '100%' }}>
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
        <Stack direction="row" spacing={2}>
          <Button
            size="small"
            variant="outlined"
            aria-label={`Add a copy of ${record.name}`}
            data-testid="copy-add"
            onClick={() => setAdding(true)}
          >
            {record.copies.length ? 'Add a newer copy' : 'Add a copy'}
          </Button>
          <QuietButton
            aria-label={`Take ${record.name} off the list`}
            data-testid="record-remove"
            onClick={() => setRemoving('record')}
          >
            Take off the list
          </QuietButton>
        </Stack>
      )}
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
    </Box>
  )
}
