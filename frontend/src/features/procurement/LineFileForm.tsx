import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import type { FormEvent, ReactNode } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import type { Purchase } from './types'

interface Props {
  label: string
  path: string
  testId: string
  fileLabel: string
  saveLabel: string
  children: ReactNode
  onSaved: (purchase: Purchase) => void
  onCancel: () => void
}

/** Typed terms plus one CSV of lines, sent together. A refusal keeps everything typed. */
export function LineFileForm(props: Props) {
  const { busy, error, run } = useAction()

  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    const purchase = await run(() => api.upload<Purchase>(props.path, form))
    if (purchase) props.onSaved(purchase)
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
          helperText="The first row names the columns: item, quantity and unit price. Description, unit and GST are read when present."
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
