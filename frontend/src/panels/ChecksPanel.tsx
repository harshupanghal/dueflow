import { useCallback, useEffect, useState } from 'react'
import { ApiError, api } from '../api/client'
import { useAction } from '../api/useAction'
import { ErrorLine } from '../components/Field'
import { labelFor } from './ValuesPanel'
import type { CaseException, CaseSummary, CheckRun } from '../api/types'

interface Props {
  caseData: CaseSummary
  onChanged: () => void
}

export function ChecksPanel({ caseData, onChanged }: Props) {
  const [run_, setRun] = useState<CheckRun | null>(null)
  const [exceptions, setExceptions] = useState<CaseException[]>([])
  const [blocked, setBlocked] = useState<{ fields: string[]; lines: string[] } | null>(null)
  const { busy, error, run } = useAction()
  const canRun = caseData.allowedActions.includes('run-checks')

  const load = useCallback(async () => {
    try {
      setRun(await api.get<CheckRun>(`/v1/cases/${caseData.caseId}/checks`))
      const ex = await api.get<{ items: CaseException[] }>(
        `/v1/cases/${caseData.caseId}/exceptions`,
      )
      setExceptions(ex.items)
    } catch {
      setRun(null)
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
      <h2 id="checks-heading">Checks</h2>
      {canRun && (
        <button
          type="button"
          data-testid="run-checks-button"
          disabled={busy}
          onClick={() => void runChecks()}
        >
          {busy ? 'Checking…' : 'Run checks'}
        </button>
      )}
      <ErrorLine message={error} />
      {blocked && (
        <div data-testid="checks-blocked">
          <p>Checks cannot run yet. Confirm these first:</p>
          <ul>
            {blocked.fields.map((f) => (
              <li key={f}>{labelFor(f)}</li>
            ))}
            {blocked.lines.map((l) => (
              <li key={l}>Match line {l} on both documents</li>
            ))}
          </ul>
        </div>
      )}
      {run_ ? (
        <div>
          {run_.stale && (
            <p data-testid="checks-stale" role="status">
              These results are out of date because values changed. Run the checks again.
            </p>
          )}
          <ul style={{ listStyle: 'none', padding: 0 }}>
            {run_.results.map((r) => (
              <li key={`${r.ruleId}-${r.lineRef}`} data-testid={`check-row-${r.lineRef ?? 'case'}`}>
                Line {r.lineRef ?? '-'}:{' '}
                <strong data-testid="check-outcome">
                  {r.outcome === 'pass' ? 'Pass' : 'Fail'}
                </strong>
                {r.outcome !== 'pass' && r.comparedValues.difference !== undefined && (
                  <span> (difference {r.comparedValues.difference})</span>
                )}
              </li>
            ))}
          </ul>
          {exceptions.map((ex) => (
            <div key={ex.exceptionId} data-testid="exception">
              {ex.statements.map((s) => (
                <div key={s.text}>
                  <p>{s.text}</p>
                  <ul>
                    {s.sources.map((src) => (
                      <li key={`${src.documentId}-${src.page}-${src.quotedText}`}>
                        “{src.quotedText}” <small>page {src.page}</small>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          ))}
        </div>
      ) : (
        <p data-testid="checks-empty">No checks have been run yet.</p>
      )}
    </section>
  )
}
