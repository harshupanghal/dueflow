import Typography from '@mui/material/Typography'
import { useCallback, useEffect, useState } from 'react'
import { api, errorText } from '../api/client'
import { useSession } from '../api/session'
import type { Buyer } from '../api/types'
import { ErrorLine } from '../components/Field'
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
      <Typography variant="h5" component="h1">
        Cases
      </Typography>
      {me && <AiProcessingSwitch initiallyOn={me.aiProcessingEnabled} />}
      <ErrorLine message={error} />
      <CaseList buyers={buyers} />
      <BuyerForms buyers={buyers} onChanged={loadBuyers} />
      <NewCaseForm buyers={buyers} />
    </>
  )
}
