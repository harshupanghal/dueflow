import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import { useState } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'

interface Props {
  caseId: string
  onDone: () => void
}

/** Pasted email text becomes a case document, read with the others when extraction runs. */
export function BuyerEmailForm({ caseId, onDone }: Props) {
  const [text, setText] = useState('')
  const [open, setOpen] = useState(false)
  const { busy, error, run } = useAction()

  async function add() {
    const added = await run(() => api.post(`/v1/cases/${caseId}/buyer-email`, { text }))
    if (added) {
      setText('')
      onDone()
    }
  }

  if (!open)
    return (
      <Button data-testid="buyer-email-open" sx={{ mt: 4, ml: -4 }} onClick={() => setOpen(true)}>
        Paste an email from the buyer
      </Button>
    )
  return (
    <Box sx={{ mt: 6, width: '100%', maxWidth: 720 }}>
      <Field
        label="Buyer's email about this invoice"
        testId="buyer-email-text"
        multiline
        minRows={4}
        helperText="Run extraction afterwards. What the email claims is used only once you confirm it."
        value={text}
        disabled={busy}
        onChange={(e) => setText(e.target.value)}
      />
      <Button
        variant="outlined"
        sx={{ mt: 3 }}
        data-testid="buyer-email-add"
        disabled={busy || text.trim() === ''}
        onClick={() => void add()}
      >
        Add email
      </Button>
      <ErrorLine message={error} />
    </Box>
  )
}
