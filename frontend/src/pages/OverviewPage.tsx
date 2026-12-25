import Stack from '@mui/material/Stack'
import { PageHeader } from '../components/PageHeader'
import { InboxPanel } from '../features/overview/InboxPanel'
import { PatternsPanel } from '../features/overview/PatternsPanel'

export default function OverviewPage() {
  return (
    <>
      <PageHeader
        title="Overview"
        description="What waits for you, and what your own records show about cash, costs and repeats."
      />
      <Stack spacing={4}>
        <InboxPanel />
        <PatternsPanel />
      </Stack>
    </>
  )
}
