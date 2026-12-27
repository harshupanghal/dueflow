import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { CaseSummary } from '../../api/types'
import { readOnlyByScreenReader } from '../../theme/tokens'
import { Columns } from '../../components/Columns'
import { EmptyState } from '../../components/EmptyState'
import { EmailFileImport } from './EmailFileImport'
import { ReplyCard } from './ReplyCard'
import { useReplies } from './useReplies'

interface Props {
  caseData: CaseSummary
  onChanged: () => void
}

/** Paste what the buyer wrote back, then confirm what kind of reply it is. */
export function RepliesPanel({ caseData, onChanged }: Props) {
  const [text, setText] = useState('')
  const { replies, error, suggesting, add, addOrFail, confirm } = useReplies(
    caseData.caseId,
    onChanged,
  )
  const submit = async () => {
    if (await add(text)) setText('')
  }
  return (
    <section aria-labelledby="replies-heading" data-testid="replies-panel">
      <Typography id="replies-heading" variant="h6" component="h2" sx={readOnlyByScreenReader}>
        Buyer replies
      </Typography>
      <Columns
        main={
          <Stack spacing={3}>
            {error && <Alert severity="error">{error}</Alert>}
            {suggesting && <Alert severity="info">Waiting for the AI suggestion…</Alert>}
            {replies.length === 0 && (
              <EmptyState
                icon="file"
                title="No replies yet"
                hint="Paste what the buyer wrote back, then confirm what kind of reply it is."
              />
            )}
            {replies.map((reply) => (
              <ReplyCard key={reply.replyId} reply={reply} onConfirm={confirm} />
            ))}
          </Stack>
        }
        side={
          <Stack spacing={3}>
            <TextField
              label="Paste the buyer's reply"
              multiline
              minRows={8}
              value={text}
              onChange={(e) => setText(e.target.value)}
              slotProps={{ htmlInput: { maxLength: 5000 } }}
            />
            <Button variant="contained" onClick={submit} disabled={!text.trim()}>
              Add reply
            </Button>
            <EmailFileImport
              caseId={caseData.caseId}
              textLabel="The buyer's reply"
              longest={5000}
              onAddText={addOrFail}
              onDone={onChanged}
            />
          </Stack>
        }
      />
    </section>
  )
}
