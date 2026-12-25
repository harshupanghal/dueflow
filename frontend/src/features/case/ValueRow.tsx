import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useEffect, useRef, useState } from 'react'
import type { ValueItem } from '../../api/types'
import { StatusChip } from '../../components/StatusChip'
import { fieldLabel, labelFor } from './labels'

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
  const [editing, setEditing] = useState(false)
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (editing) input.current?.focus()
  }, [editing])
  const confirmed = CONFIRMED.has(item.status)
  const unresolved = !confirmed && (item.status === 'unresolved' || item.proposedValue === null)
  const key = item.fieldKey
  const status = item.status[0].toUpperCase() + item.status.slice(1)
  return (
    <Box
      component="li"
      data-testid={`value-row-${key}`}
      sx={{
        py: 3,
        borderTop: 1,
        borderColor: 'divider',
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: 3,
      }}
    >
      <Typography
        variant="body2"
        color="textSecondary"
        sx={{ width: { xs: '100%', md: 200 }, overflowWrap: 'anywhere' }}
      >
        {fieldLabel(key)}
      </Typography>
      <Box sx={{ flex: '1 1 240px', minWidth: 0 }}>
        {confirmed ? (
          <Typography data-testid={`value-current-${key}`} sx={{ fontWeight: 500 }}>
            {item.currentValue}
          </Typography>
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
          <Typography variant="body2" color="textSecondary" data-testid={`value-source-${key}`}>
            “{item.source.quotedText}” <small>page {item.source.page}</small>
          </Typography>
        )}
        {key.startsWith('email.') && !confirmed && canEdit && (
          <Typography variant="body2">
            The buyer’s claim. To dismiss it, type “none” in the box.
          </Typography>
        )}
      </Box>
      <span data-testid="value-status">
        <StatusChip
          kind={confirmed ? 'success' : unresolved ? 'danger' : 'warning'}
          label={status}
        />
      </span>
      {canEdit && (
        <Stack
          direction="row"
          spacing={2}
          useFlexGap
          sx={{ flexWrap: 'wrap', alignItems: 'center' }}
        >
          {!confirmed && !unresolved && (
            <Button
              variant="outlined"
              data-testid={`value-confirm-${key}`}
              disabled={busy}
              onClick={() => onSave(item, 'confirm')}
            >
              Confirm
            </Button>
          )}
          {unresolved || editing ? (
            <>
              <TextField
                size="small"
                sx={{ width: 180 }}
                value={text}
                inputRef={input}
                placeholder={unresolved ? 'Value on the document' : 'Correct value'}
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
                data-testid={`value-save-${key}`}
                disabled={busy || text.trim() === ''}
                onClick={() => {
                  onSave(item, unresolved ? 'enter' : 'correct', text.trim())
                  setEditing(false)
                  setText('')
                }}
              >
                {unresolved ? 'Enter' : 'Save'}
              </Button>
              {editing && !unresolved && <Button onClick={() => setEditing(false)}>Cancel</Button>}
            </>
          ) : (
            <Button
              data-testid={`value-edit-${key}`}
              aria-label={`Correct ${labelFor(key)}`}
              disabled={busy}
              onClick={() => setEditing(true)}
            >
              Correct
            </Button>
          )}
        </Stack>
      )}
    </Box>
  )
}
