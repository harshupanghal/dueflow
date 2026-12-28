import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../../api/client'
import type { components } from '../../api/schema'
import type { Buyer } from '../../api/types'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { money } from '../../components/money'
import { RowLink } from '../../components/RowLink'
import { SearchField } from '../../components/SearchField'
import { ZohoInvoiceForm } from './ZohoInvoiceForm'

type Invoices = components['schemas']['OutsideInvoices']
export type OutsideInvoice = Invoices['invoices'][number]

const SHOWN = 50

/** Invoices in Zoho Books; one of them becomes a case with its own PDF in it. */
export function ZohoInvoices({ buyers }: { buyers: Buyer[] }) {
  const navigate = useNavigate()
  const { state, data, error, reload } = useResource(
    () => api.get<Invoices>('/v1/connections/zoho/invoices'),
    [],
  )
  const [search, setSearch] = useState('')
  const [chosen, setChosen] = useState<OutsideInvoice | null>(null)

  if (chosen)
    return (
      <>
        <Button size="small" sx={{ mb: 3 }} onClick={() => setChosen(null)}>
          Back to the list
        </Button>
        <ZohoInvoiceForm
          invoice={chosen}
          buyers={buyers}
          onCreated={(caseId) => navigate(`/cases/${caseId}`)}
        />
      </>
    )
  const found = (data?.invoices ?? []).filter((i) =>
    `${i.invoiceNumber} ${i.party}`.toLowerCase().includes(search.trim().toLowerCase()),
  )
  return (
    <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
      <SearchField
        hint="Invoice or customer"
        value={search}
        onChange={setSearch}
        testId="zoho-invoice-search"
      />
      <Box component="ul" sx={{ listStyle: 'none', m: 0, mt: 4, p: 0 }}>
        {found.slice(0, SHOWN).map((i) => (
          <Box
            component="li"
            key={i.invoiceId}
            data-testid="zoho-invoice"
            sx={{ position: 'relative', py: 3, borderTop: 1, borderColor: 'divider' }}
          >
            {i.alreadyAdded ? (
              <Typography>{i.invoiceNumber}</Typography>
            ) : (
              <RowLink testId="zoho-invoice-open" onOpen={() => setChosen(i)}>
                {i.invoiceNumber}
              </RowLink>
            )}
            <Typography variant="body2" color="textSecondary">
              {[i.party, i.date, i.total && `${i.currency} ${money(i.total)}`]
                .filter(Boolean)
                .join(', ')}
              {i.alreadyAdded && '. In a case already.'}
            </Typography>
          </Box>
        ))}
      </Box>
      <Typography variant="body2" color="textSecondary" role="status" sx={{ py: 3 }}>
        {found.length === 0 && 'Nothing found. '}
        {found.length > SHOWN && `${SHOWN} of ${found.length} shown. Search to see the others. `}
        {data?.more && 'Only the newest 200 invoices are listed.'}
      </Typography>
    </DataRegion>
  )
}
