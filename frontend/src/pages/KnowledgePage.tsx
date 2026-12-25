import Stack from '@mui/material/Stack'
import { PageHeader } from '../components/PageHeader'
import { LibraryPanel } from '../features/knowledge/LibraryPanel'
import { SearchPanel } from '../features/knowledge/SearchPanel'

export default function KnowledgePage() {
  return (
    <>
      <PageHeader
        title="Knowledge"
        description="Where a policy, a procedure or an earlier case says what to do."
      />
      <Stack spacing={4}>
        <SearchPanel />
        <LibraryPanel />
      </Stack>
    </>
  )
}
