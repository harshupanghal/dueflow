import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine } from '../../components/Field'
import { PasswordField } from '../../components/PasswordField'

export function PasswordForm() {
  const [currentPassword, setCurrent] = useState('')
  const [newPassword, setNew] = useState('')
  const [changed, setChanged] = useState(false)
  const { busy, error, run } = useAction()

  async function save(event: FormEvent) {
    event.preventDefault()
    setChanged(false)
    const done = await run(async () => {
      await api.post('/v1/me/password', { currentPassword, newPassword })
      return true
    })
    if (!done) return
    setCurrent('')
    setNew('')
    setChanged(true)
  }

  return (
    <Stack component="form" spacing={3} onSubmit={(e) => void save(e)} sx={{ maxWidth: 420 }}>
      <PasswordField
        label="Current password"
        testId="password-current"
        autoComplete="current-password"
        value={currentPassword}
        onChange={setCurrent}
      />
      <PasswordField
        label="New password"
        testId="password-new"
        autoComplete="new-password"
        value={newPassword}
        onChange={setNew}
      />
      <Button
        type="submit"
        variant="outlined"
        data-testid="password-save"
        disabled={busy || currentPassword === '' || newPassword === ''}
        sx={{ alignSelf: 'flex-start' }}
      >
        {busy ? 'Changing…' : 'Change password'}
      </Button>
      {changed && (
        <Alert severity="success" role="status">
          Your password is changed. Every other device was signed out.
        </Alert>
      )}
      <ErrorLine message={error} />
    </Stack>
  )
}
