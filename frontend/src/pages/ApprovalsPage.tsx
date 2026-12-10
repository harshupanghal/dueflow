import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { ApprovalQueue } from '../features/approvals/ApprovalQueue'

/** The backend decides who may see the queue and says so in plain words. */
export default function ApprovalsPage() {
  return (
    <>
      <PageHeader title="Approvals" description="Messages waiting to be approved, oldest first." />
      <Panel>
        <ApprovalQueue />
      </Panel>
    </>
  )
}
