import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api, errorText } from '../api/client'
import { useSession } from '../api/session'
import { ApprovalPanel } from '../panels/ApprovalPanel'
import { ChecksPanel } from '../panels/ChecksPanel'
import { DocumentsPanel } from '../panels/DocumentsPanel'
import { ValuesPanel } from '../panels/ValuesPanel'
import type { CaseSummary } from '../api/types'

export default function CasePage() {
  const { caseId = '' } = useParams()
  const { me } = useSession()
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
      <p role="alert" data-testid="case-error">
        {error}
      </p>
    )
  }
  if (!caseData) return <p role="status">Loading the case…</p>

  return (
    <div>
      <h1>
        Case {caseData.caseNumber}{' '}
        <small data-testid="case-state">{caseData.state.replace(/-/g, ' ')}</small>
      </h1>
      <p>
        PO {caseData.poReference}
        {caseData.invoiceNumber ? `, invoice ${caseData.invoiceNumber}` : ''}
      </p>
      <DocumentsPanel caseData={caseData} onChanged={reload} />
      <ValuesPanel caseData={caseData} onChanged={reload} />
      <ChecksPanel caseData={caseData} onChanged={reload} />
      <ApprovalPanel caseData={caseData} isOwner={me?.role === 'owner'} onChanged={reload} />
    </div>
  )
}
