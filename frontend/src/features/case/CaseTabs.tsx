import Box from '@mui/material/Box'
import Card from '@mui/material/Card'
import Tab from '@mui/material/Tab'
import Tabs from '@mui/material/Tabs'
import { useState } from 'react'
import type { CaseSummary } from '../../api/types'
import { ApprovalPanel } from './ApprovalPanel'
import { ChecksPanel } from './ChecksPanel'
import { DocumentsPanel } from './DocumentsPanel'
import { HistoryPanel } from './HistoryPanel'
import { PaymentsPanel } from './PaymentsPanel'
import { RepliesPanel } from './RepliesPanel'
import { ValuesPanel } from './ValuesPanel'

const LABELS = ['Documents', 'Values', 'Checks', 'Message', 'Replies', 'Payments', 'History']
const TAB_FOR_STATE: Record<string, number> = {
  'values-review': 1,
  'ready-for-checks': 2,
  'checks-complete': 2,
  'awaiting-approval': 3,
  sent: 3,
}

interface Props {
  caseData: CaseSummary
  onChanged: () => void
}

/** Panels stay mounted while hidden, so a running extraction keeps being followed. */
export function CaseTabs({ caseData, onChanged }: Props) {
  const [tab, setTab] = useState(() => TAB_FOR_STATE[caseData.state] ?? 0)
  const panels = [
    <DocumentsPanel key="documents" caseData={caseData} onChanged={onChanged} />,
    <ValuesPanel key="values" caseData={caseData} onChanged={onChanged} />,
    <ChecksPanel key="checks" caseData={caseData} onChanged={onChanged} />,
    <ApprovalPanel key="message" caseData={caseData} onChanged={onChanged} />,
    <RepliesPanel key="replies" caseData={caseData} onChanged={onChanged} />,
    <PaymentsPanel key="payments" caseData={caseData} onChanged={onChanged} />,
    <HistoryPanel key="history" events={caseData.timeline ?? []} />,
  ]
  return (
    <Card variant="outlined">
      <Tabs
        value={tab}
        onChange={(_, value: number) => setTab(value)}
        variant="scrollable"
        sx={{ borderBottom: 1, borderColor: 'divider', px: 2 }}
      >
        {LABELS.map((label) => (
          <Tab key={label} label={label} data-testid={`tab-${label.toLowerCase()}`} />
        ))}
      </Tabs>
      {panels.map((panel, index) => (
        <Box key={LABELS[index]} hidden={tab !== index} sx={{ p: { xs: 4, sm: 6 } }}>
          {panel}
        </Box>
      ))}
    </Card>
  )
}
