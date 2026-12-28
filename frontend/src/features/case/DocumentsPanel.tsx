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
import { SectionHeader } from '../../components/SectionHeader'
import { BuyerEmailForm } from './BuyerEmailForm'
import { EmailFileImport } from './EmailFileImport'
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
      <SectionHeader
        id="documents-heading"
        underTab
        title="Documents"
        hint={`${added} of ${TYPES.length} added`}
        action={
          canExtract && (
            <Button
              variant="contained"
              data-testid="extract-button"
              disabled={busy || active}
              onClick={() => void extract()}
            >
              {active ? 'Reading documents…' : 'Run extraction'}
            </Button>
          )
        }
      />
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
        component="ul"
        sx={{ listStyle: 'none', m: 0, p: 0, borderBottom: 1, borderColor: 'divider' }}
      >
        {TYPES.map(([type, label]) => (
          <DocumentSlot
            key={type}
            caseId={caseData.caseId}
            buyerId={caseData.buyerId}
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
      <Box sx={{ display: 'flex', flexWrap: 'wrap', columnGap: 8 }}>
        {caseData.allowedActions.includes('add-buyer-email') && !email && (
          <BuyerEmailForm caseId={caseData.caseId} onDone={onChanged} />
        )}
        {canUpload && (
          <EmailFileImport
            caseId={caseData.caseId}
            textLabel="Buyer's email about this invoice"
            longest={20000}
            onAddText={
              caseData.allowedActions.includes('add-buyer-email') && !email
                ? (text) => api.post(`/v1/cases/${caseData.caseId}/buyer-email`, { text })
                : undefined
            }
            onDone={onChanged}
          />
        )}
      </Box>
    </section>
  )
}
