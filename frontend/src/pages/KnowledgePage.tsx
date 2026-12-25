import { PageHeader } from '../components/PageHeader'
import { PageTabs } from '../components/PageTabs'
import { LibraryPanel } from '../features/knowledge/LibraryPanel'
import { SearchPanel } from '../features/knowledge/SearchPanel'

export default function KnowledgePage() {
  return (
    <>
      <PageHeader
        title="Knowledge"
        description="Where a policy, a procedure or an earlier case says what to do."
      />
      <PageTabs
        label="Knowledge"
        tabs={[
          { id: 'search', label: 'Search', content: <SearchPanel /> },
          { id: 'documents', label: 'Company documents', content: <LibraryPanel /> },
        ]}
      />
    </>
  )
}
