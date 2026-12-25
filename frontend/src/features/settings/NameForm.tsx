import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import { useSession } from '../../api/session'
import type { Me } from '../../api/types'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'

interface Props {
  label: string
  testId: string
  path: '/v1/me' | '/v1/workspace'
  current: string
  autoComplete?: string
  placeholder?: string
  /** An empty name is allowed and takes it back. */
  optional?: boolean
}

/** One name that is saved by itself: the person's, or the workspace's. */
export function NameForm({ label, testId, path, current, optional = false, ...input }: Props) {
  const { change } = useSession()
  const [name, setName] = useState(current)
  const [saved, setSaved] = useState(false)
  const { busy, error, run } = useAction()
  const typed = name.trim()

  async function save(event: FormEvent) {
    event.preventDefault()
    setSaved(false)
    if (await run(() => change(() => api.patch<Me>(path, { name: typed })))) setSaved(true)
  }

  return (
    <Stack component="form" spacing={3} onSubmit={(e) => void save(e)} sx={{ maxWidth: 420 }}>
      <Field
        label={label}
        testId={testId}
        value={name}
        onChange={(e) => {
          setName(e.target.value)
          setSaved(false)
        }}
        {...input}
      />
      <Button
        type="submit"
        variant="outlined"
        data-testid={`${testId}-save`}
        disabled={busy || typed === current || (!optional && typed === '')}
        sx={{ alignSelf: 'flex-start' }}
      >
        {busy ? 'Saving…' : 'Save'}
      </Button>
      {saved && (
        <Alert severity="success" role="status">
          Saved.
        </Alert>
      )}
      <ErrorLine message={error} />
    </Stack>
  )
}
