import { useState } from 'react'
import type { CaseSummary } from '../../api/types'
import { PageTabs } from '../../components/PageTabs'
import { ApprovalPanel } from './ApprovalPanel'
import { ChecksPanel } from './ChecksPanel'
import { DocumentsPanel } from './DocumentsPanel'
import { HistoryPanel } from './HistoryPanel'
import { PaymentsPanel } from './PaymentsPanel'
import { RepliesPanel } from './RepliesPanel'
import { ValuesPanel } from './ValuesPanel'

const PART_FOR_STATE: Record<string, string> = {
  'values-review': 'values',
  'ready-for-checks': 'checks',
  'checks-complete': 'checks',
  'awaiting-approval': 'message',
  sent: 'message',
}

/** How many of the first parts (documents, values, checks, message) are behind a case. */
const DONE: Record<string, number> = {
  'documents-ready': 1,
  'values-review': 1,
  'ready-for-checks': 2,
  'checks-complete': 3,
  'awaiting-approval': 3,
  sent: 4,
  accepted: 4,
  closed: 4,
}

interface Props {
  caseData: CaseSummary
  onChanged: () => void
}

/** The case opens at the part its state asks for. */
export function CaseTabs({ caseData, onChanged }: Props) {
  const [initial] = useState(() => PART_FOR_STATE[caseData.state] ?? 'documents')
  const part = { caseData, onChanged }
  const done = DONE[caseData.state] ?? 0
  return (
    <PageTabs
      label="Parts of the case"
      initial={initial}
      tabs={[
        {
          id: 'documents',
          label: 'Documents',
          done: done > 0,
          content: <DocumentsPanel {...part} />,
        },
        { id: 'values', label: 'Values', done: done > 1, content: <ValuesPanel {...part} /> },
        { id: 'checks', label: 'Checks', done: done > 2, content: <ChecksPanel {...part} /> },
        { id: 'message', label: 'Message', done: done > 3, content: <ApprovalPanel {...part} /> },
        { id: 'replies', label: 'Replies', content: <RepliesPanel {...part} /> },
        { id: 'payments', label: 'Payments', content: <PaymentsPanel {...part} /> },
        {
          id: 'history',
          label: 'History',
          content: <HistoryPanel events={caseData.timeline ?? []} />,
        },
      ]}
    />
  )
}
