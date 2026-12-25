import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import type { FormEvent, ReactNode } from 'react'
import { api } from '../api/client'
import { useAction } from '../api/useAction'
import { ErrorLine, Field } from './Field'

interface Props<T> {
  label: string
  path: string
  testId: string
  fileLabel: string
  fileHint: string
  saveLabel: string
  children: ReactNode
  onSaved: (saved: T) => void
  onCancel: () => void
}

/** Typed terms plus one CSV of lines, sent together. A refusal keeps everything typed. */
export function LineFileForm<T>(props: Props<T>) {
  const { busy, error, run } = useAction()

  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    const saved = await run(() => api.upload<T>(props.path, form))
    if (saved) props.onSaved(saved)
  }

  return (
    <form
      aria-label={props.label}
      data-testid={`${props.testId}-form`}
      onSubmit={(e) => void save(e)}
    >
      <Stack spacing={2} sx={{ maxWidth: 640, mb: 5 }}>
        {props.children}
        <Field
          label={props.fileLabel}
          name="file"
          type="file"
          testId={`${props.testId}-file`}
          required
          helperText={props.fileHint}
        />
        <ErrorLine message={error} />
        <Stack direction="row" spacing={2}>
          <Button
            type="submit"
            variant="contained"
            size="small"
            disabled={busy}
            data-testid={`${props.testId}-save`}
          >
            {busy ? 'Reading…' : props.saveLabel}
          </Button>
          <Button size="small" disabled={busy} onClick={props.onCancel}>
            Cancel
          </Button>
        </Stack>
      </Stack>
    </form>
  )
}
