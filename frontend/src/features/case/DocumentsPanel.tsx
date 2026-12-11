import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useEffect, useState } from 'react'
import { api } from '../../api/client'
import type { CaseSummary, Job } from '../../api/types'
import { useAction } from '../../api/useAction'
import { DocumentLink } from '../../components/DocumentLink'
import { ErrorLine } from '../../components/Field'
import { Icon } from '../../components/Icon'
import { BuyerEmailForm } from './BuyerEmailForm'
import { DocumentSlot } from './DocumentSlot'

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

  const documents = caseData.documents ?? []
  const find = (type: string) => documents.find((d) => d.documentType === type)
  const added = TYPES.filter(([type]) => find(type)).length
  const email = find(EMAIL)
  const others = documents.filter((d) => !TYPES.some(([type]) => type === d.documentType))
  return (
    <section aria-labelledby="documents-heading" data-testid="documents-panel">
      <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 4, alignItems: 'center', mb: 5 }}>
        <Box sx={{ flexGrow: 1 }}>
          <Typography id="documents-heading" variant="h6" component="h2">
            Documents
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {added} of {TYPES.length} added
          </Typography>
        </Box>
        {canExtract && (
          <Button
            variant="contained"
            size="large"
            data-testid="extract-button"
            disabled={busy || active}
            onClick={() => void extract()}
          >
            {active ? 'Reading documents…' : 'Run extraction'}
          </Button>
        )}
      </Box>
      {job && (
        <Alert
          severity={job.status === 'failed' ? 'error' : 'info'}
          data-testid="job-status"
          sx={{ mb: 4 }}
        >
          {job.status === 'succeeded' && 'Extraction finished.'}
          {job.status === 'failed' &&
            `Extraction failed${job.failureReason ? `: ${job.failureReason}` : ''}. Try again, or enter the values by hand on the Values tab.`}
          {active && 'Extraction is running.'}
        </Alert>
      )}
      <ErrorLine message={error} />
      <Box
        sx={{
          display: 'grid',
          gap: 4,
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'repeat(2, minmax(0, 1fr))' },
        }}
      >
        {TYPES.map(([type, label]) => (
          <DocumentSlot
            key={type}
            caseId={caseData.caseId}
            type={type}
            label={label}
            accepts={`PDF or image${type === 'po' || type === 'invoice' ? ', or CSV of lines' : ''}`}
            document={find(type)}
            disabled={!canUpload}
            onDone={onChanged}
          />
        ))}
      </Box>
      {others.map((d) => (
        <Box
          key={d.documentId}
          data-testid={`document-${d.documentType}`}
          sx={{ display: 'flex', gap: 3, alignItems: 'center', mt: 4 }}
        >
          <Icon name="file" sx={{ color: 'primary.main' }} />
          <Typography variant="body2" sx={{ flexGrow: 1, minWidth: 0 }} noWrap>
            {d.documentType === EMAIL ? 'Buyer email' : d.documentType}: {d.name}
          </Typography>
          <DocumentLink documentId={d.documentId} label={`Download ${d.name}`} />
        </Box>
      ))}
      {caseData.allowedActions.includes('add-buyer-email') && !email && (
        <BuyerEmailForm caseId={caseData.caseId} onDone={onChanged} />
      )}
    </section>
  )
}
