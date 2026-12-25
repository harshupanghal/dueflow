import Button from '@mui/material/Button'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { ErrorLine, Field } from './Field'

interface Props {
  busy: boolean
  error: string | null
  initial?: string
  onName: (name: string) => void
}

/** Naming a new workspace: the one thing that is asked of a new Owner. */
export function WorkspaceName({ busy, error, initial = '', onName }: Props) {
  const [name, setName] = useState(initial)
  function submit(event: FormEvent) {
    event.preventDefault()
    onName(name)
  }
  return (
    <form onSubmit={submit} data-testid="workspace-form">
      <Field
        label="Workspace name"
        placeholder="Your company’s name"
        autoComplete="organization"
        testId="workspace-name"
        value={name}
        onChange={(e) => setName(e.target.value)}
      />
      <ErrorLine message={error} />
      <Button
        type="submit"
        variant="contained"
        size="large"
        fullWidth
        sx={{ mt: 3 }}
        data-testid="workspace-create"
        disabled={busy || name.trim() === ''}
      >
        {busy ? 'Creating…' : 'Create workspace'}
      </Button>
    </form>
  )
}
