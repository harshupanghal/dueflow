import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../../api/client'
import { CHOOSE } from '../../api/firstPage'
import { useSession } from '../../api/session'
import type { Me } from '../../api/types'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import { SidePanel } from '../../components/SidePanel'

/** Says what goes, and asks for the name so that nobody deletes the wrong workspace. */
export function DeleteWorkspace({ name, onClose }: { name: string; onClose: () => void }) {
  const { change } = useSession()
  const navigate = useNavigate()
  const [typed, setTyped] = useState('')
  const { busy, error, run } = useAction()

  async function remove(event: FormEvent) {
    event.preventDefault()
    const done = await run(() =>
      change(() => api.del<Me>('/v1/workspace', { confirmName: typed.trim() })),
    )
    if (done) navigate(CHOOSE)
  }

  return (
    <SidePanel open title={`Delete ${name}?`} onClose={onClose}>
      <Stack component="form" spacing={4} onSubmit={(e) => void remove(e)}>
        <Typography>
          Everyone is signed out of it at once, and nobody can open its cases, orders, payments,
          documents or history.
        </Typography>
        <Typography>
          For 7 days an Owner can restore it from the list of workspaces. After that, everything in
          it is erased and cannot be brought back.
        </Typography>
        <Field
          label={`Type ${name} to confirm`}
          testId="workspace-delete-name"
          autoComplete="off"
          value={typed}
          onChange={(e) => setTyped(e.target.value)}
        />
        <Button
          type="submit"
          color="error"
          variant="contained"
          size="large"
          data-testid="workspace-delete-confirm"
          disabled={busy || typed.trim() !== name}
        >
          {busy ? 'Deleting…' : 'Delete workspace'}
        </Button>
        <ErrorLine message={error} />
      </Stack>
    </SidePanel>
  )
}
