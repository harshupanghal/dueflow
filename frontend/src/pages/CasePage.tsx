import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, errorText } from '../api/client'
import type { CaseSummary } from '../api/types'
import { Icon } from '../components/Icon'
import { PageHeader } from '../components/PageHeader'
import { StateChip } from '../components/StateChip'
import { CaseProgress } from '../features/case/CaseProgress'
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
      <Button
        component={Link}
        to="/cases"
        size="small"
        startIcon={<Icon name="back" />}
        sx={{ ml: -2, mb: 2 }}
      >
        All cases
      </Button>
      <PageHeader
        title={
          <>
            Case {caseData.caseNumber}{' '}
            <Box component="span" data-testid="case-state" sx={{ verticalAlign: 'middle', ml: 2 }}>
              <StateChip state={caseData.state} />
            </Box>
          </>
        }
        description={`PO ${caseData.poReference}${
          caseData.invoiceNumber ? `, invoice ${caseData.invoiceNumber}` : ''
        }`}
        actions={
          <LifecyclePanel
            caseData={caseData}
            onChanged={reload}
            onDeleted={() => navigate('/cases')}
          />
        }
      />
      <CaseProgress state={caseData.state} />
      <CaseTabs caseData={caseData} onChanged={reload} />
    </>
  )
}
