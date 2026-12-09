import { useEffect, useRef, useState } from 'react'
import { api } from '../api/client'
import { useAction } from '../api/useAction'
import { ErrorLine } from '../components/Field'
import type { CaseSummary, Job } from '../api/types'

interface Props {
  caseData: CaseSummary
  onChanged: () => void
  /** How often a running extraction is checked; shortened in tests. */
  pollMs?: number
}

function UploadRow({
  caseId,
  type,
  label,
  disabled,
  onDone,
}: {
  caseId: string
  type: 'po' | 'invoice'
  label: string
  disabled: boolean
  onDone: () => void
}) {
  const input = useRef<HTMLInputElement>(null)
  const { busy, error, run } = useAction()
  const [refused, setRefused] = useState<string[]>([])

  async function upload() {
    const file = input.current?.files?.[0]
    if (!file) return
    const form = new FormData()
    form.append('documentType', type)
    form.append('files', file)
    const result = await run(() =>
      api.upload<{ refused: { name?: string; reason?: string }[] }>(
        `/v1/cases/${caseId}/documents`,
        form,
      ),
    )
    if (result) {
      setRefused(result.refused.map((r) => `${r.name ?? 'The file'}: ${r.reason ?? 'refused'}`))
      onDone()
    }
  }

  return (
    <div style={{ marginBottom: 8 }}>
      <label htmlFor={`upload-${type}`}>{label}</label>{' '}
      <input
        id={`upload-${type}`}
        ref={input}
        type="file"
        accept="application/pdf"
        data-testid={`upload-input-${type}`}
        disabled={disabled || busy}
      />{' '}
      <button
        type="button"
        data-testid={`upload-button-${type}`}
        disabled={disabled || busy}
        onClick={() => void upload()}
      >
        {busy ? 'Uploading…' : 'Upload'}
      </button>
      <ErrorLine message={error} />
      {refused.map((r) => (
        <p key={r} role="alert" data-testid={`upload-refused-${type}`}>
          {r}
        </p>
      ))}
    </div>
  )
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

  const docs = caseData.documents ?? []
  return (
    <section aria-labelledby="documents-heading" data-testid="documents-panel">
      <h2 id="documents-heading">Documents</h2>
      <ul>
        {docs.map((d) => (
          <li key={d.documentId} data-testid={`document-${d.documentType}`}>
            {d.documentType === 'po' ? 'Purchase order' : 'Invoice'}: {d.name} ({d.pageCount}{' '}
            {d.pageCount === 1 ? 'page' : 'pages'})
          </li>
        ))}
      </ul>
      <UploadRow
        caseId={caseData.caseId}
        type="po"
        label="Purchase order (PDF)"
        disabled={!canUpload}
        onDone={onChanged}
      />
      <UploadRow
        caseId={caseData.caseId}
        type="invoice"
        label="Invoice (PDF)"
        disabled={!canUpload}
        onDone={onChanged}
      />
      {canExtract && (
        <button
          type="button"
          data-testid="extract-button"
          disabled={busy || active}
          onClick={() => void extract()}
        >
          {active ? 'Reading documents…' : 'Run extraction'}
        </button>
      )}
      {job && (
        <p role="status" data-testid="job-status">
          {job.status === 'succeeded' && 'Extraction finished.'}
          {job.status === 'failed' &&
            `Extraction failed${job.failureReason ? `: ${job.failureReason}` : ''}. Try again or enter the values by hand.`}
          {active && 'Extraction is running.'}
        </p>
      )}
      <ErrorLine message={error} />
    </section>
  )
}
