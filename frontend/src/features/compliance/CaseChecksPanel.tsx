import Table from '@mui/material/Table'
import TableBody from '@mui/material/TableBody'
import TableCell from '@mui/material/TableCell'
import TableContainer from '@mui/material/TableContainer'
import TableHead from '@mui/material/TableHead'
import TableRow from '@mui/material/TableRow'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { count } from '../../components/count'
import { DataRegion } from '../../components/DataRegion'
import { Panel } from '../../components/Panel'
import { DocumentChoice } from './DocumentChoice'
import { PeriodForm } from './PeriodForm'
import type { CaseChecks, CaseReadiness } from './types'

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
    <Panel>
      <section aria-labelledby="case-checks-title">
        <Typography id="case-checks-title" variant="h6" component="h2" sx={{ mb: 2 }}>
          Case documents
        </Typography>
        <Typography variant="body2" color="text.secondary" sx={{ mb: 3, maxWidth: '75ch' }}>
          The pack is a ZIP your accountant can open without DueFlow: lists of cases and findings,
          and the original documents of the cases below. It gives no tax or legal opinion.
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
              {checks.cases.length > 0 && (
                <TableContainer>
                  <Table size="small" aria-labelledby="case-checks-title">
                    <TableHead>
                      <TableRow>
                        <TableCell>Case</TableCell>
                        <TableCell>What to look at</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {checks.cases.map((c) => (
                        <CaseRow key={c.caseId} item={c} />
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              )}
            </>
          )}
        </DataRegion>
      </section>
    </Panel>
  )
}

function Summary({ checks }: { checks: CaseChecks }) {
  const found = checks.cases.filter((c) => c.findings.length + c.openExceptions > 0).length
  return (
    <Typography data-testid="case-checks-summary" sx={{ my: 3 }}>
      {count(checks.caseCount, 'case')}, {found} with something to look at.
      {checks.undatedCount > 0 &&
        ` ${checks.undatedCount} without a known invoice date, kept in every period.`}
    </Typography>
  )
}

function CaseRow({ item }: { item: CaseReadiness }) {
  return (
    <TableRow data-testid="case-check" sx={{ verticalAlign: 'top' }}>
      <TableCell sx={{ minWidth: 120 }}>
        <Link to={`/cases/${item.caseId}`}>{item.caseNumber}</Link>
        <Typography variant="body2" color="text.secondary">
          {item.buyerName}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          {item.invoiceNumber && `Invoice ${item.invoiceNumber}, `}
          {item.invoiceDate ?? 'date not known'}
        </Typography>
      </TableCell>
      <TableCell>
        {item.findings.map((f) => (
          <Typography key={f.text} variant="body2">
            {f.otherCaseId ? <Link to={`/cases/${f.otherCaseId}`}>{f.text}</Link> : f.text}
            {f.unconfirmed && ' (read by AI, not confirmed)'}
          </Typography>
        ))}
        {item.openExceptions > 0 && (
          <Typography variant="body2">
            <Link to={`/cases/${item.caseId}`}>{count(item.openExceptions, 'open exception')}</Link>{' '}
            from the invoice checks
          </Typography>
        )}
        {item.unread.length > 0 && (
          <Typography variant="body2" color="text.secondary">
            Not read, so not compared: {item.unread.join(', ')}
          </Typography>
        )}
      </TableCell>
    </TableRow>
  )
}
