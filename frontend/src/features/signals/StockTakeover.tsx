import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { api } from '../../api/client'
import type { components } from '../../api/schema'
import { useAction } from '../../api/useAction'
import { count } from '../../components/count'
import { ErrorLine } from '../../components/Field'
import type { Signals } from './types'

type Added = components['schemas']['StockAdded']

interface Props {
  path: string
  testId: string
  /** What becomes the count, said before it does. */
  children: ReactNode
  onChanged: (signals: Signals) => void
}

/** The stock another program knows of, taken over as the newest count. */
export function StockTakeover({ path, testId, children, onChanged }: Props) {
  const { busy, error, run } = useAction()
  const [added, setAdded] = useState<Added | null>(null)

  async function bring() {
    const done = await run(async () => {
      const said = await api.post<Added>(path)
      onChanged(await api.get<Signals>('/v1/signals'))
      return said
    })
    if (done) setAdded(done)
  }

  return (
    <>
      <Typography sx={{ mb: 4 }}>{children}</Typography>
      <ErrorLine message={error} />
      {added ? (
        <Alert severity="success" role="status" data-testid={`${testId}-done`}>
          {count(added.items, 'item')} counted.
          {added.leftOut > 0 && ` ${count(added.leftOut, 'item')} left out, without a count.`}
        </Alert>
      ) : (
        <Button
          variant="contained"
          disabled={busy}
          data-testid={`${testId}-add`}
          onClick={() => void bring()}
        >
          {busy ? 'Reading…' : 'Import the stock'}
        </Button>
      )}
    </>
  )
}
