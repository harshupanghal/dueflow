import Alert from '@mui/material/Alert'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { useAction } from '../api/useAction'
import { useResource } from '../api/useResource'
import { useState } from 'react'
import { count } from './count'
import { DataRegion } from './DataRegion'
import { ErrorLine } from './Field'
import { PickList } from './PickList'

type Companies = components['schemas']['OutsideCompanies']
type Added = components['schemas']['CompaniesAdded']

interface Props {
  kind: 'customer' | 'vendor'
  /** What one of them is called here: "buyer" or "supplier". */
  one: string
  onAdded: () => void
}

/** Customers or vendors in Zoho Books, added here as buyers or suppliers. */
export function ZohoCompanies({ kind, one, onAdded }: Props) {
  const path = `/v1/connections/zoho/companies/${kind}`
  const { state, data, error, reload } = useResource(() => api.get<Companies>(path), [path])
  const adding = useAction()
  const [added, setAdded] = useState<Added | null>(null)

  async function add(contactIds: string[]) {
    const done = await adding.run(() => api.post<Added>(path, { contactIds }))
    if (!done) return
    setAdded(done)
    onAdded()
    reload()
  }

  return (
    <>
      {added && (
        <Alert severity="success" role="status" sx={{ mb: 4 }}>
          {count(added.added, one)} added.
          {added.skipped.length > 0 && ` Here already: ${added.skipped.join(', ')}.`}
        </Alert>
      )}
      <ErrorLine message={adding.error} />
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        <PickList
          label={`${one}s in Zoho Books`}
          items={(data?.companies ?? []).map((c) => ({
            id: c.contactId,
            title: c.name,
            detail: c.email,
            blocked: c.alreadyAdded ? 'Here already.' : null,
          }))}
          more={data?.more ?? false}
          searchHint="Name"
          most={50}
          busy={adding.busy}
          testId="zoho-company"
          action={(n) => (n ? `Add ${count(n, one)}` : `Add ${one}s`)}
          onChosen={(ids) => void add(ids)}
        />
      </DataRegion>
    </>
  )
}
