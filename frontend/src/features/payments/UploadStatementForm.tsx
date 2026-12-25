import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useRef } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import type { PaymentStatementResult } from './types'

interface Props {
  onUploaded: () => void
}

export function UploadStatementForm({ onUploaded }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const { busy, error, run } = useAction()

  async function upload() {
    const file = input.current?.files?.[0]
    if (!file) return
    const form = new FormData()
    form.append('file', file)
    const result = await run(() =>
      api.upload<PaymentStatementResult>('/v1/payments/statements', form),
    )
    if (result) {
      if (input.current) input.current.value = ''
      onUploaded()
    }
  }

  return (
    <Box sx={{ maxWidth: 560, mb: 8 }}>
      <Stack direction="row" spacing={2} sx={{ alignItems: 'flex-end' }}>
        <Field
          label="Bank statement (CSV)"
          testId="upload-statement-input"
          type="file"
          inputRef={input}
          disabled={busy}
        />
        <Button
          variant="outlined"
          sx={{ flexShrink: 0, minWidth: 112 }}
          data-testid="upload-statement-button"
          disabled={busy}
          onClick={() => void upload()}
        >
          {busy ? 'Uploading…' : 'Upload'}
        </Button>
      </Stack>
      <ErrorLine message={error} />
    </Box>
  )
}
