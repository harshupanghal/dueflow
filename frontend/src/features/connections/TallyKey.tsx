import Link from '@mui/material/Link'
import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import type { components } from '../../api/schema'
import { useAction } from '../../api/useAction'
import type { Connections } from '../../api/useConnections'
import { ErrorLine, Field } from '../../components/Field'

type Made = components['schemas']['TallyKey']

interface Props {
  /** A key is in use already, and a new one stops it. */
  replaces: boolean
  onConnected: (view: Connections) => void
}

/** DueFlow never reaches into the office: a small program there sends what Tally answers. */
export function TallyKey({ replaces, onConnected }: Props) {
  const { busy, error, run } = useAction()
  const [key, setKey] = useState<string | null>(null)

  async function make() {
    const made = await run(() => api.post<Made>('/v1/connections/tally'))
    if (!made) return
    setKey(made.key)
    onConnected({ connections: made.connections, available: made.available })
  }

  return (
    <Stack spacing={4}>
      <Typography variant="body2">
        A small program runs on the computer where Tally is open. It asks Tally for the stock and
        the sales orders and sends them here. It opens nothing to the internet and changes nothing
        in Tally. The computer needs Python 3.9 or newer.
      </Typography>
      <Typography variant="body2">
        1.{' '}
        <Link href="/v1/connections/tally/program" download>
          Download the program
        </Link>{' '}
        to that computer.
      </Typography>
      <Typography variant="body2">
        2. In TallyPrime, open Help, Settings, Connectivity and let it act as Both, on port 9000.
      </Typography>
      <Typography variant="body2">
        3. Make a key here, run the program, and give it the address of this page and the key.
      </Typography>
      {key ? (
        <>
          <Field
            label="Key"
            testId="tally-key"
            value={key}
            helperText="Copy it now. It is not shown again."
            slotProps={{ htmlInput: { 'data-testid': 'tally-key', readOnly: true } }}
            onFocus={(e) => (e.target as HTMLInputElement).select()}
          />
          <Typography variant="body2" color="textSecondary">
            To send every day, let the Windows Task Scheduler run the program.
          </Typography>
        </>
      ) : (
        <>
          {replaces && (
            <Alert severity="warning">
              The key in use now stops working when you make another.
            </Alert>
          )}
          <Button
            variant="contained"
            data-testid="tally-key-make"
            disabled={busy}
            onClick={() => void make()}
          >
            {busy ? 'Making…' : 'Make a key'}
          </Button>
        </>
      )}
      <ErrorLine message={error} />
    </Stack>
  )
}
