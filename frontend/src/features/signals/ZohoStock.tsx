import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import type { components } from '../../api/schema'
import { useAction } from '../../api/useAction'
import { count } from '../../components/count'
import { ErrorLine } from '../../components/Field'
import type { Signals } from './types'

type Added = components['schemas']['StockAdded']

/** The stock on hand in Zoho Books, taken over as today's count. */
export function ZohoStock({ onChanged }: { onChanged: (signals: Signals) => void }) {
  const { busy, error, run } = useAction()
  const [added, setAdded] = useState<Added | null>(null)

  async function bring() {
    const done = await run(async () => {
      const said = await api.post<Added>('/v1/connections/zoho/stock')
      onChanged(await api.get<Signals>('/v1/signals'))
      return said
    })
    if (done) setAdded(done)
  }

  return (
    <>
      <Typography sx={{ mb: 4 }}>
        The stock on hand of every active item becomes the newest stock count, true today. Items
        Zoho Books keeps no count of are left out.
      </Typography>
      <ErrorLine message={error} />
      {added ? (
        <Alert severity="success" role="status" data-testid="zoho-stock-done">
          {count(added.items, 'item')} counted.
          {added.leftOut > 0 && ` ${count(added.leftOut, 'item')} left out, without a count.`}
        </Alert>
      ) : (
        <Button
          variant="contained"
          disabled={busy}
          data-testid="zoho-stock-add"
          onClick={() => void bring()}
        >
          {busy ? 'Reading…' : 'Import the stock'}
        </Button>
      )}
    </>
  )
}
