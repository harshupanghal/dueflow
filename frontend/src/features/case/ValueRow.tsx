import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { ValueItem } from '../../api/types'
import { StatusChip } from '../../components/StatusChip'
import { labelFor } from './labels'

export type SaveAction = 'confirm' | 'correct' | 'enter'

interface Props {
  item: ValueItem
  canEdit: boolean
  busy: boolean
  onSave: (item: ValueItem, action: SaveAction, value?: string) => void
}

export const CONFIRMED = new Set(['confirmed', 'corrected', 'entered'])

export function ValueRow({ item, canEdit, busy, onSave }: Props) {
  const [text, setText] = useState('')
  const confirmed = CONFIRMED.has(item.status)
  const unresolved = !confirmed && (item.status === 'unresolved' || item.proposedValue === null)
  const key = item.fieldKey
  const status = item.status[0].toUpperCase() + item.status.slice(1)
  return (
    <Box
      component="li"
      data-testid={`value-row-${key}`}
      sx={{
        py: 4,
        borderColor: 'divider',
        '&:not(:last-of-type)': { borderBottom: 1, borderColor: 'divider' },
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: 3,
      }}
    >
      <Box sx={{ flex: '1 1 280px', minWidth: 0 }}>
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap', mb: 1 }}>
          <Typography variant="subtitle2">{labelFor(key)}</Typography>
          <span data-testid="value-status">
            <StatusChip
              kind={confirmed ? 'success' : unresolved ? 'danger' : 'warning'}
              label={status}
            />
          </span>
        </Stack>
        {confirmed ? (
          <Typography data-testid={`value-current-${key}`}>Value: {item.currentValue}</Typography>
        ) : unresolved ? (
          <Typography data-testid={`value-unresolved-${key}`}>
            Unresolved: we could not read this reliably. Enter it from the document.
          </Typography>
        ) : (
          <Typography data-testid={`value-proposed-${key}`}>
            Proposed, not confirmed: {item.proposedValue}
            {item.confidence !== null && ` (confidence ${Math.round(item.confidence * 100)}%)`}
          </Typography>
        )}
        {item.source && (
          <Typography variant="body2" color="text.secondary" data-testid={`value-source-${key}`}>
            “{item.source.quotedText}” <small>page {item.source.page}</small>
          </Typography>
        )}
        {key.startsWith('email.') && !confirmed && canEdit && (
          <Typography variant="body2">
            The buyer’s claim. To dismiss it, type “none” in the box.
          </Typography>
        )}
      </Box>
      {canEdit && (
        <Stack
          direction="row"
          spacing={2}
          useFlexGap
          sx={{ flexWrap: 'wrap', alignItems: 'center' }}
        >
          {!confirmed && !unresolved && (
            <Button
              variant="contained"
              size="small"
              data-testid={`value-confirm-${key}`}
              disabled={busy}
              onClick={() => onSave(item, 'confirm')}
            >
              Confirm
            </Button>
          )}
          <TextField
            size="small"
            sx={{ width: 160 }}
            value={text}
            placeholder="New value"
            onChange={(e) => setText(e.target.value)}
            slotProps={{
              htmlInput: {
                'data-testid': `value-input-${key}`,
                'aria-label': `${unresolved ? 'Enter' : 'Correct'} ${labelFor(key)}`,
              },
            }}
          />
          <Button
            variant="outlined"
            size="small"
            data-testid={`value-save-${key}`}
            disabled={busy || text.trim() === ''}
            onClick={() => onSave(item, unresolved ? 'enter' : 'correct', text.trim())}
          >
            {unresolved ? 'Enter' : 'Correct'}
          </Button>
        </Stack>
      )}
    </Box>
  )
}
