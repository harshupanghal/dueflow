import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useCallback, useEffect, useState } from 'react'
import { ApiError, api } from '../../api/client'
import type { CaseException, CaseSummary, CheckRun } from '../../api/types'
import { useAction } from '../../api/useAction'
import { EmptyState } from '../../components/EmptyState'
import { ErrorLine } from '../../components/Field'
import { SectionHeader } from '../../components/SectionHeader'
import { CheckSummary } from './CheckSummary'
import { ExceptionList, ResultList } from './ChecksResults'
import { labelFor } from './labels'

interface Props {
  caseData: CaseSummary
  onChanged: () => void
}

export function ChecksPanel({ caseData, onChanged }: Props) {
  const [latest, setLatest] = useState<CheckRun | null>(null)
  const [exceptions, setExceptions] = useState<CaseException[]>([])
  const [blocked, setBlocked] = useState<{ fields: string[]; lines: string[] } | null>(null)
  const { busy, error, run } = useAction()
  const canRun = caseData.allowedActions.includes('run-checks')

  const load = useCallback(async () => {
    try {
      setLatest(await api.get<CheckRun>(`/v1/cases/${caseData.caseId}/checks`))
      const path = `/v1/cases/${caseData.caseId}/exceptions`
      setExceptions((await api.get<{ items: CaseException[] }>(path)).items)
    } catch {
      setLatest(null)
      setExceptions([])
    }
  }, [caseData.caseId])

  useEffect(() => {
    void load()
  }, [load, caseData.contentVersion, caseData.state])

  async function runChecks() {
    setBlocked(null)
    const result = await run(async () => {
      try {
        return await api.post<CheckRun>(`/v1/cases/${caseData.caseId}/checks`)
      } catch (e) {
        if (e instanceof ApiError && e.code === 'checks_blocked') {
          setBlocked({
            fields: (e.details.unconfirmedFields as string[] | undefined) ?? [],
            lines: (e.details.unmatchedLines as string[] | undefined) ?? [],
          })
        }
        throw e
      }
    })
    if (result) {
      await load()
      onChanged()
    }
  }

  return (
    <section aria-labelledby="checks-heading" data-testid="checks-panel">
      <SectionHeader
        id="checks-heading"
        underTab
        title="Checks"
        hint={latest && <CheckSummary results={latest.results} />}
        action={
          canRun && (
            <Button
              variant="contained"
              data-testid="run-checks-button"
              disabled={busy}
              onClick={() => void runChecks()}
            >
              {busy ? 'Checking…' : 'Run checks'}
            </Button>
          )
        }
      />
      <ErrorLine message={error} />
      {blocked && (
        <Alert severity="warning" data-testid="checks-blocked">
          Checks cannot run yet. Confirm these first:
          <ul>
            {blocked.fields.map((f) => (
              <li key={f}>{labelFor(f)}</li>
            ))}
            {blocked.lines.map((l) => (
              <li key={l}>Match line {l} on both documents</li>
            ))}
          </ul>
        </Alert>
      )}
      {latest ? (
        <>
          {latest.stale && (
            <Alert severity="warning" data-testid="checks-stale" role="status">
              These results are out of date because values changed. Run the checks again.
            </Alert>
          )}
          {exceptions.length > 0 && (
            <Box component="section" aria-label="What to look at" sx={{ mb: 12 }}>
              <Typography variant="subtitle1" component="h3" sx={{ mb: 3 }}>
                What to look at
              </Typography>
              <ExceptionList
                items={exceptions}
                canResolve={caseData.allowedActions.includes('resolve-exception')}
                onChanged={() => {
                  void load()
                  onChanged()
                }}
              />
            </Box>
          )}
          <Typography variant="subtitle1" component="h3" sx={{ mb: 3 }}>
            Every check
          </Typography>
          <ResultList results={latest.results} />
        </>
      ) : (
        <Box sx={{ mt: 4 }}>
          <EmptyState
            icon="approvals"
            testId="checks-empty"
            title="No checks have been run yet."
            hint="Confirm the values first. The checks then compare the order, invoice and delivery."
          />
        </Box>
      )}
    </section>
  )
}
