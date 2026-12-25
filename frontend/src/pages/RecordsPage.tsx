import Stack from '@mui/material/Stack'
import { PageHeader } from '../components/PageHeader'
import { CaseChecksPanel } from '../features/compliance/CaseChecksPanel'
import { RecordsPanel } from '../features/compliance/RecordsPanel'

export default function RecordsPage() {
  return (
    <>
      <PageHeader
        title="Records"
        description="Which records are missing, about to end, or do not agree with each other."
      />
      <Stack spacing={4}>
        <RecordsPanel />
        <CaseChecksPanel />
      </Stack>
    </>
  )
}
