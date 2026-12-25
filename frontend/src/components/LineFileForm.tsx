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
  /** Told of the chosen file, when it may need reading before it can be sent. */
  onFile?: (file: File | null) => void
  /** Sent in place of the chosen file: what a person checked of it. */
  checked?: () => File | null
  /** What was read of the file, shown under it. */
  reading?: ReactNode
  /** Nothing can be saved yet. */
  waiting?: boolean
  onSaved: (saved: T) => void
  onCancel: () => void
}

/** Typed terms plus one file, sent together. A refusal keeps everything typed. */
export function LineFileForm<T>(props: Props<T>) {
  const { busy, error, run } = useAction()

  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    const checked = props.checked?.()
    if (checked) form.set('file', checked)
    const saved = await run(() => api.upload<T>(props.path, form))
    if (saved) props.onSaved(saved)
  }

  return (
    <form
      aria-label={props.label}
      data-testid={`${props.testId}-form`}
      onSubmit={(e) => void save(e)}
    >
      <Stack spacing={4} sx={{ maxWidth: 640, mb: 5 }}>
        {props.children}
        <Field
          label={props.fileLabel}
          name="file"
          type="file"
          testId={`${props.testId}-file`}
          required
          helperText={props.fileHint}
          onChange={(e) => props.onFile?.((e.target as HTMLInputElement).files?.[0] ?? null)}
        />
        {props.reading}
        <ErrorLine message={error} />
        <Stack direction="row" spacing={2}>
          <Button
            type="submit"
            variant="contained"
            size="small"
            disabled={busy || props.waiting}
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
