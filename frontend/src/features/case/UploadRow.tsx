import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useRef, useState } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'

interface Props {
  caseId: string
  type: string
  label: string
  disabled: boolean
  onDone: () => void
}

export function UploadRow({ caseId, type, label, disabled, onDone }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const { busy, error, run } = useAction()
  const [refused, setRefused] = useState<string[]>([])

  async function upload() {
    const file = input.current?.files?.[0]
    if (!file) return
    const form = new FormData()
    form.append('documentType', type)
    form.append('files', file)
    const result = await run(() =>
      api.upload<{ refused: { name?: string; reason?: string }[] }>(
        `/v1/cases/${caseId}/documents`,
        form,
      ),
    )
    if (result) {
      setRefused(result.refused.map((r) => `${r.name ?? 'The file'}: ${r.reason ?? 'refused'}`))
      onDone()
    }
  }

  return (
    <div>
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mt: 1 }}>
        <Field
          label={label}
          testId={`upload-input-${type}`}
          type="file"
          inputRef={input}
          disabled={disabled || busy}
        />
        <Button
          variant="outlined"
          data-testid={`upload-button-${type}`}
          disabled={disabled || busy}
          onClick={() => void upload()}
        >
          {busy ? 'Uploading…' : 'Upload'}
        </Button>
      </Stack>
      <ErrorLine message={error} />
      {refused.map((r) => (
        <Alert key={r} severity="warning" role="alert" data-testid={`upload-refused-${type}`}>
          {r}
        </Alert>
      ))}
    </div>
  )
}
