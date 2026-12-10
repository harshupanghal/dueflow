import Alert from '@mui/material/Alert'
import Typography from '@mui/material/Typography'
import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api, errorText } from '../api/client'
import type { CaseSummary } from '../api/types'
import { CaseTabs } from '../features/case/CaseTabs'
import { LifecyclePanel } from '../features/case/LifecyclePanel'

export default function CasePage() {
  const { caseId = '' } = useParams()
  const navigate = useNavigate()
  const [caseData, setCaseData] = useState<CaseSummary | null>(null)
  const [error, setError] = useState<string | null>(null)

  const reload = useCallback(() => {
    api
      .get<CaseSummary>(`/v1/cases/${caseId}`)
      .then((c) => {
        setCaseData(c)
        setError(null)
      })
      .catch((e) => setError(errorText(e)))
  }, [caseId])

  useEffect(() => {
    reload()
  }, [reload])

  if (error) {
    return (
      <Alert severity="error" role="alert" data-testid="case-error">
        {error}
      </Alert>
    )
  }
  if (!caseData) return <p role="status">Loading the case…</p>

  return (
    <>
      <Typography variant="h5" component="h1">
        Case {caseData.caseNumber}{' '}
        <Typography component="small" color="text.secondary" data-testid="case-state">
          {caseData.state.replace(/-/g, ' ')}
        </Typography>
      </Typography>
      <Typography>
        PO {caseData.poReference}
        {caseData.invoiceNumber ? `, invoice ${caseData.invoiceNumber}` : ''}
      </Typography>
      <LifecyclePanel caseData={caseData} onChanged={reload} onDeleted={() => navigate('/cases')} />
      <CaseTabs caseData={caseData} onChanged={reload} />
    </>
  )
}
