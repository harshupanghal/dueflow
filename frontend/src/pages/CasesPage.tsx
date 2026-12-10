import Box from '@mui/material/Box'
import Stack from '@mui/material/Stack'
import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from '../api/client'
import { useSession } from '../api/session'
import type { Buyer } from '../api/types'
import { ErrorLine } from '../components/Field'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { AiProcessingSwitch } from '../features/cases/AiProcessingSwitch'
import { BuyerForms } from '../features/cases/BuyerForms'
import { CaseList } from '../features/cases/CaseList'
import { NewCaseForm } from '../features/cases/NewCaseForm'

export default function CasesPage() {
  const { me } = useSession()
  const [buyers, setBuyers] = useState<Buyer[]>([])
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
        description="One case per invoice: its documents, the values you confirmed and what was sent."
      />
      <ErrorLine message={error} />
      <Box
        sx={{
          display: 'grid',
          gap: 6,
          alignItems: 'start',
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', lg: 'minmax(0, 1fr) 340px' },
        }}
      >
        <Panel>
          <CaseList buyers={buyers} />
        </Panel>
        <Stack spacing={4}>
          <Panel>
            <NewCaseForm buyers={buyers} />
          </Panel>
          <Panel>
            <BuyerForms buyers={buyers} onChanged={loadBuyers} />
          </Panel>
          {me && <AiProcessingSwitch initiallyOn={me.aiProcessingEnabled} />}
        </Stack>
      </Box>
    </>
  )
}
