import Button from '@mui/material/Button'
import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from '../api/client'
import type { Buyer } from '../api/types'
import { ErrorLine } from '../components/Field'
import { PageHeader } from '../components/PageHeader'
import { PageTabs } from '../components/PageTabs'
import { SidePanel } from '../components/SidePanel'
import { BuyersPanel } from '../features/cases/BuyersPanel'
import { CaseList } from '../features/cases/CaseList'
import { NewCaseForm } from '../features/cases/NewCaseForm'

export default function CasesPage() {
  const [buyers, setBuyers] = useState<Buyer[]>([])
  const [adding, setAdding] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadBuyers = useCallback(() => {
    api
      .get<{ items: Buyer[] }>('/v1/buyers')
      .then((d) => setBuyers(d.items))
      .catch((e) => setError(errorText(e)))
  }, [])

  useEffect(() => {
    loadBuyers()
  }, [loadBuyers])

  return (
    <>
      <PageHeader
        title="Cases"
        description="One case per invoice, from its documents to the buyer’s answer."
        actions={
          <Button variant="contained" data-testid="case-add" onClick={() => setAdding(true)}>
            New case
          </Button>
        }
      />
      <ErrorLine message={error} />
      <PageTabs
        label="Cases and buyers"
        tabs={[
          { id: 'cases', label: 'Cases', content: <CaseList buyers={buyers} /> },
          {
            id: 'buyers',
            label: 'Buyers',
            content: <BuyersPanel buyers={buyers} onChanged={loadBuyers} />,
          },
        ]}
      />
      <SidePanel open={adding} title="New case" onClose={() => setAdding(false)}>
        <NewCaseForm buyers={buyers} onLeave={() => setAdding(false)} />
      </SidePanel>
    </>
  )
}
