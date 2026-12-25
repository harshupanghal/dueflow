import { PageHeader } from '../components/PageHeader'
import { PageTabs } from '../components/PageTabs'
import { CaseChecksPanel } from '../features/compliance/CaseChecksPanel'
import { RecordsPanel } from '../features/compliance/RecordsPanel'

export default function RecordsPage() {
  return (
    <>
      <PageHeader
        title="Records"
        description="Which records are missing, about to end, or do not agree with each other."
      />
      <PageTabs
        label="Records"
        tabs={[
          { id: 'records', label: 'Company and suppliers', content: <RecordsPanel /> },
          { id: 'case-documents', label: 'Case documents', content: <CaseChecksPanel /> },
        ]}
      />
    </>
  )
}
