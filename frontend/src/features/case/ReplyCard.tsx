import Button from '@mui/material/Button'
import MenuItem from '@mui/material/MenuItem'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { Reply } from './useReplies'

const TYPES: Record<string, string> = {
  'correction-request': 'Asks for a correction',
  'partial-acceptance': 'Accepts part of it',
  objection: 'Objects',
  acceptance: 'Accepts',
  other: 'Something else',
}

interface Props {
  reply: Reply
  onConfirm: (replyId: string, classification: string) => void
}

/** One reply. An AI suggestion is labelled as such until a person confirms a type. */
export function ReplyCard({ reply, onConfirm }: Props) {
  const [picked, setPicked] = useState('')
  const choice = picked || reply.classification || ''
  const confirmed = reply.classificationStatus === 'confirmed'
  const note = {
    none: 'Not classified yet.',
    proposed: 'Suggested by AI. Check it, then confirm.',
    unavailable: 'No AI suggestion was available. Choose the type yourself.',
    confirmed: 'Confirmed by a person.',
  }[reply.classificationStatus]
  return (
    <Paper variant="outlined" sx={{ p: 5 }} data-testid="reply">
      <Typography sx={{ whiteSpace: 'pre-wrap' }}>{reply.text}</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mt: 2, mb: 4 }}>
        {new Date(reply.receivedAt).toLocaleString()} · {note}
      </Typography>
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
        <TextField
          select
          size="small"
          label="Type of reply"
          value={choice}
          onChange={(e) => setPicked(e.target.value)}
          sx={{ minWidth: 240 }}
        >
          {Object.entries(TYPES).map(([value, label]) => (
            <MenuItem key={value} value={value}>
              {label}
            </MenuItem>
          ))}
        </TextField>
        <Button
          variant="contained"
          disabled={!choice || (confirmed && choice === reply.classification)}
          onClick={() => onConfirm(reply.replyId, choice)}
        >
          Confirm
        </Button>
      </Stack>
    </Paper>
  )
}
