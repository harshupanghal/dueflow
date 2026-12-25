import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { count } from '../../components/count'
import { DataRegion } from '../../components/DataRegion'
import { CaseChecksTable } from './CaseChecksTable'
import { DocumentChoice } from './DocumentChoice'
import { PeriodForm } from './PeriodForm'
import type { CaseChecks } from './types'

/** Cases with a missing document or details that do not agree, and the pack for the accountant. */
export function CaseChecksPanel() {
  const [query, setQuery] = useState('')
  const { state, data, error, reload } = useResource(
    () => api.get<CaseChecks>(`/v1/compliance/cases${query}`),
    [query],
  )
  // After a choice of documents the list is replaced in place, so the choice keeps its focus.
  const [changed, setChanged] = useState<{ query: string; checks: CaseChecks } | null>(null)
  const checks = changed?.query === query ? changed.checks : data
  return (
    <section aria-label="Case documents">
      <Typography variant="body2" color="textSecondary" sx={{ mb: 3, maxWidth: '75ch' }}>
        The pack is a ZIP your accountant can open without DueFlow: lists of cases and findings, and
        the original documents of the cases below. It gives no tax or legal opinion.
      </Typography>
      <PeriodForm
        query={query}
        onChosen={(chosen) => {
          setChanged(null)
          setQuery(chosen)
        }}
      />
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {checks && (
          <>
            <DocumentChoice
              checks={checks}
              query={query}
              onChanged={(saved) => setChanged({ query, checks: saved })}
            />
            <Summary checks={checks} />
            {checks.cases.length > 0 && <CaseChecksTable cases={checks.cases} />}
          </>
        )}
      </DataRegion>
    </section>
  )
}

function Summary({ checks }: { checks: CaseChecks }) {
  const found = checks.cases.filter((c) => c.findings.length + c.openExceptions > 0).length
  return (
    <Typography data-testid="case-checks-summary" sx={{ mt: 9, mb: 4 }} variant="h6" component="h2">
      {count(checks.caseCount, 'case')}, {found} with something to look at.
      {checks.undatedCount > 0 &&
        ` ${checks.undatedCount} without a known invoice date, kept in every period.`}
    </Typography>
  )
}
