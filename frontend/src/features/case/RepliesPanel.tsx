import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { CaseSummary } from '../../api/types'
import { ReplyCard } from './ReplyCard'
import { useReplies } from './useReplies'

interface Props {
  caseData: CaseSummary
  onChanged: () => void
}

/** Paste what the buyer wrote back, then confirm what kind of reply it is. */
export function RepliesPanel({ caseData, onChanged }: Props) {
  const [text, setText] = useState('')
  const { replies, error, suggesting, add, confirm } = useReplies(caseData.caseId, onChanged)
  const submit = async () => {
    if (await add(text)) setText('')
  }
  return (
    <section aria-labelledby="replies-heading" data-testid="replies-panel">
      <Typography id="replies-heading" variant="h6" component="h2" gutterBottom>
        Buyer replies
      </Typography>
      <Stack spacing={2}>
        {error && <Alert severity="error">{error}</Alert>}
        <TextField
          label="Paste the buyer's reply"
          multiline
          minRows={4}
          value={text}
          onChange={(e) => setText(e.target.value)}
          slotProps={{ htmlInput: { maxLength: 5000 } }}
        />
        <Button variant="contained" onClick={submit} disabled={!text.trim()}>
          Add reply
        </Button>
        {suggesting && <Alert severity="info">Waiting for the AI suggestion…</Alert>}
        {replies.map((reply) => (
          <ReplyCard key={reply.replyId} reply={reply} onConfirm={confirm} />
        ))}
      </Stack>
    </section>
  )
}
