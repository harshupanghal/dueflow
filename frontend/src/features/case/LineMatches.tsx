import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { useCallback, useEffect, useState } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine } from '../../components/Field'
import { MatchRow } from './MatchRow'
import type { Line, Match } from './MatchRow'

interface Listing {
  items: Match[]
  poLines: Line[]
  invoiceLines: Line[]
  deliveryLines: Line[]
}

interface Props {
  caseId: string
  /** Changes whenever the values do, so the lines are read again. */
  revision: string
  canEdit: boolean
  onChanged: () => void
}

/** True when the line numbers differ between documents, or a person has already decided. */
function needed({ items, poLines, invoiceLines, deliveryLines }: Listing): boolean {
  if (items.length > 0) return true
  const po = new Set(poLines.map((l) => l.lineRef))
  const others = [...invoiceLines, ...deliveryLines]
  if (po.size === 0 || others.length === 0) return false
  return (
    others.some((l) => !po.has(l.lineRef)) ||
    (invoiceLines.length > 0 && invoiceLines.length < po.size)
  )
}

export function LineMatches({ caseId, revision, canEdit, onChanged }: Props) {
  const [listing, setListing] = useState<Listing | null>(null)
  const { busy, error, run } = useAction()
  const url = `/v1/cases/${caseId}/line-matches`

  const load = useCallback(async () => setListing(await api.get<Listing>(url)), [url])

  useEffect(() => {
    load().catch(() => setListing(null))
  }, [load, revision])

  if (!listing?.poLines || !needed(listing)) return null

  const save = async (body: Record<string, unknown>) => {
    await run(() => api.put(url, body))
    await load().catch(() => undefined)
    onChanged()
  }

  return (
    <Box data-testid="line-matches" sx={{ my: 6 }}>
      <Typography variant="h6" component="h3">
        Match the lines
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3, maxWidth: '65ch' }}>
        The documents number their lines differently. Say which lines are the same item, so the
        quantities and prices can be compared.
      </Typography>
      <ErrorLine message={error} />
      <Box component="ul" sx={{ listStyle: 'none', p: 0, m: 0 }}>
        {listing.poLines.map((line) => {
          const match = listing.items.find((m) => m.poLineRef === line.lineRef)
          return (
            <MatchRow
              key={`${line.lineRef}-${match?.matchVersion ?? 0}`}
              line={line}
              invoiceLines={listing.invoiceLines}
              deliveryLines={listing.deliveryLines}
              match={match}
              canEdit={canEdit}
              busy={busy}
              onSave={(body) => void save(body)}
            />
          )
        })}
      </Box>
    </Box>
  )
}
