import Box from '@mui/material/Box'
import { Link } from 'react-router-dom'
import { count } from '../../components/count'
import { Icon } from '../../components/Icon'
import { Records } from '../../components/Records'
import { Detail, RowLink } from '../../components/RowLink'
import { StatusIcon } from '../../components/StatusChip'
import type { Column, View } from '../../components/useRows'
import type { CaseReadiness } from './types'
import { missingDocuments } from './words'

const isMissing = (f: CaseReadiness['findings'][number]) => f.kind === 'missing-document'
const differs = (c: CaseReadiness) => c.findings.some((f) => !isMissing(f))

const VIEWS: View<CaseReadiness>[] = [
  { id: 'missing', label: 'Document missing', match: (c) => c.findings.some(isMissing) },
  { id: 'differs', label: 'Details that do not agree', match: differs },
  { id: 'exceptions', label: 'Open exceptions', match: (c) => c.openExceptions > 0 },
  { id: 'unread', label: 'Not read', match: (c) => c.unread.length > 0 },
]

const COLUMNS: Column<CaseReadiness>[] = [
  {
    id: 'case',
    header: 'Case',
    width: '22%',
    sortBy: (c) => c.buyerName,
    cell: (c) => (
      <RowLink to={`/cases/${c.caseId}`} detail={c.buyerName}>
        {c.caseNumber}
      </RowLink>
    ),
  },
  {
    id: 'invoice',
    header: 'Invoice',
    width: '18%',
    sortBy: (c) => c.invoiceDate,
    cell: (c) => (
      <>
        {c.invoiceNumber ?? 'No number'}
        <Detail>{c.invoiceDate ?? 'date not known'}</Detail>
      </>
    ),
  },
  { id: 'missing', header: 'Missing', width: '26%', cell: (c) => <Missing item={c} /> },
  { id: 'other', header: 'Also look at', cell: (c) => <Other item={c} /> },
]

/** Every case with something to look at: which documents it lacks, and what does not agree. */
export function CaseChecksTable({ cases }: { cases: CaseReadiness[] }) {
  return (
    <Records
      label="Case documents"
      rows={cases}
      columns={COLUMNS}
      rowKey={(c) => c.caseId}
      rowTestId="case-check"
      search={{
        hint: 'Case, buyer or invoice',
        text: (c) => `${c.caseNumber} ${c.buyerName} ${c.invoiceNumber ?? ''}`,
      }}
      views={VIEWS}
    />
  )
}

function Missing({ item }: { item: CaseReadiness }) {
  const names = missingDocuments(item.findings.filter(isMissing).map((f) => f.text))
  if (names.length === 0)
    return (
      <Box sx={{ display: 'flex', gap: 2, color: 'text.secondary' }}>
        <Icon name="check" sx={{ fontSize: 18 }} />
        Nothing missing
      </Box>
    )
  return (
    <Box sx={{ display: 'flex', gap: 2 }}>
      <StatusIcon kind="warning" label="" />
      {names.join(', ')}
    </Box>
  )
}

function Other({ item }: { item: CaseReadiness }) {
  return (
    <>
      {item.findings
        .filter((f) => !isMissing(f))
        .map((f) => (
          <div key={f.text}>
            {f.otherCaseId ? <Link to={`/cases/${f.otherCaseId}`}>{f.text}</Link> : f.text}
            {f.unconfirmed && ' (read by AI, not confirmed)'}
          </div>
        ))}
      {item.openExceptions > 0 && (
        <div>{count(item.openExceptions, 'open exception')} from the invoice checks</div>
      )}
      {item.unread.length > 0 && (
        <Detail>Not read, so not compared: {item.unread.join(', ')}</Detail>
      )}
    </>
  )
}
