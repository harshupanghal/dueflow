import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import List from '@mui/material/List'
import ListItem from '@mui/material/ListItem'
import ListItemText from '@mui/material/ListItemText'
import Typography from '@mui/material/Typography'
import { useEffect, useState } from 'react'
import { api } from '../../api/client'
import type { CaseSummary, Job } from '../../api/types'
import { useAction } from '../../api/useAction'
import { DocumentLink } from '../../components/DocumentLink'
import { ErrorLine } from '../../components/Field'
import { Icon } from '../../components/Icon'
import { BuyerEmailForm } from './BuyerEmailForm'
import { UploadRow } from './UploadRow'

const TYPES = [
  ['po', 'Purchase order'],
  ['invoice', 'Invoice'],
  ['delivery-evidence', 'Delivery challan'],
  ['buyer-receipt', 'Goods receipt'],
] as const

const EMAIL = 'buyer-email'

interface Props {
  caseData: CaseSummary
  onChanged: () => void
  /** How often a running extraction is checked; shortened in tests. */
  pollMs?: number
}

export function DocumentsPanel({ caseData, onChanged, pollMs = 1500 }: Props) {
  const canUpload = caseData.allowedActions.includes('upload-documents')
  const canExtract = caseData.allowedActions.includes('run-extraction')
  const { busy, error, run } = useAction()
  const [job, setJob] = useState<Job | null>(null)
  const jobId = job?.jobId
  const active = job?.status === 'queued' || job?.status === 'running'

  useEffect(() => {
    if (!jobId || !active) return
    const timer = setInterval(() => {
      api
        .get<Job>(`/v1/jobs/${jobId}`)
        .then((j) => {
          setJob(j)
          if (j.status !== 'queued' && j.status !== 'running') onChanged()
        })
        .catch(() => undefined)
    }, pollMs)
    return () => clearInterval(timer)
  }, [jobId, active, pollMs, onChanged])

  async function extract() {
    const started = await run(() => api.post<Job>(`/v1/cases/${caseData.caseId}/extractions`))
    if (started) setJob(started)
  }

  const names: Record<string, string> = { ...Object.fromEntries(TYPES), [EMAIL]: 'Buyer email' }
  const hasEmail = (caseData.documents ?? []).some((d) => d.documentType === EMAIL)
  return (
    <section aria-labelledby="documents-heading" data-testid="documents-panel">
      <Typography id="documents-heading" variant="h6" component="h2">
        Documents
      </Typography>
      <List dense sx={{ mb: 4 }}>
        {(caseData.documents ?? []).map((d) => (
          <ListItem
            key={d.documentId}
            divider
            data-testid={`document-${d.documentType}`}
            secondaryAction={
              <DocumentLink documentId={d.documentId} label={`Download ${d.name}`} />
            }
          >
            <Icon name="file" sx={{ mr: 3, color: 'primary.main' }} />
            <ListItemText
              primary={names[d.documentType] ?? d.documentType}
              secondary={`${d.name} (${d.pageCount} ${d.pageCount === 1 ? 'page' : 'pages'})`}
            />
          </ListItem>
        ))}
      </List>
      {TYPES.map(([type, label]) => (
        <UploadRow
          key={type}
          caseId={caseData.caseId}
          type={type}
          label={`${label} (PDF or image${type === 'po' || type === 'invoice' ? ', or CSV of lines' : ''})`}
          disabled={!canUpload}
          onDone={onChanged}
        />
      ))}
      {caseData.allowedActions.includes('add-buyer-email') && !hasEmail && (
        <BuyerEmailForm caseId={caseData.caseId} onDone={onChanged} />
      )}
      {canExtract && (
        <Button
          variant="contained"
          sx={{ mt: 4 }}
          data-testid="extract-button"
          disabled={busy || active}
          onClick={() => void extract()}
        >
          {active ? 'Reading documents…' : 'Run extraction'}
        </Button>
      )}
      {job && (
        <Alert severity={job.status === 'failed' ? 'error' : 'info'} data-testid="job-status">
          {job.status === 'succeeded' && 'Extraction finished.'}
          {job.status === 'failed' &&
            `Extraction failed${job.failureReason ? `: ${job.failureReason}` : ''}. Try again, or enter the values by hand on the Values tab.`}
          {active && 'Extraction is running.'}
        </Alert>
      )}
      <ErrorLine message={error} />
    </section>
  )
}
