import List from '@mui/material/List'
import ListItemButton from '@mui/material/ListItemButton'
import ListItemText from '@mui/material/ListItemText'
import Typography from '@mui/material/Typography'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, errorText } from '../api/client'
import { useSession } from '../api/session'
import type { Buyer, CaseSummary } from '../api/types'
import { ErrorLine } from '../components/Field'
import { AiProcessingSwitch } from '../features/cases/AiProcessingSwitch'
import { BuyerForms } from '../features/cases/BuyerForms'
import { NewCaseForm } from '../features/cases/NewCaseForm'

export default function CasesPage() {
  const { me } = useSession()
  const [cases, setCases] = useState<CaseSummary[]>([])
  const [buyers, setBuyers] = useState<Buyer[]>([])
  const [error, setError] = useState<string | null>(null)

  const loadBuyers = useCallback(() => {
    api
      .get<{ items: Buyer[] }>('/v1/buyers')
      .then((d) => setBuyers(d.items))
      .catch((e) => setError(errorText(e)))
  }, [])

  useEffect(() => {
    api
      .get<{ items: CaseSummary[] }>('/v1/cases')
      .then((d) => setCases(d.items))
      .catch((e) => setError(errorText(e)))
    loadBuyers()
  }, [loadBuyers])

  return (
    <>
      <Typography variant="h5" component="h1">
        Cases
      </Typography>
      {me && <AiProcessingSwitch initiallyOn={me.aiProcessingEnabled} />}
      <ErrorLine message={error} />
      {cases.length === 0 ? (
        <Typography data-testid="cases-empty">
          No cases yet. Add a buyer, then create your first case.
        </Typography>
      ) : (
        <List>
          {cases.map((c) => (
            <ListItemButton
              key={c.caseId}
              component={Link}
              to={`/cases/${c.caseId}`}
              data-testid={`case-item-${c.caseNumber}`}
            >
              <ListItemText
                primary={`${c.caseNumber} · PO ${c.poReference}`}
                secondary={c.state.replace(/-/g, ' ')}
              />
            </ListItemButton>
          ))}
        </List>
      )}
      <BuyerForms buyers={buyers} onChanged={loadBuyers} />
      <NewCaseForm buyers={buyers} />
    </>
  )
}
