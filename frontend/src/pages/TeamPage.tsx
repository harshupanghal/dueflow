import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { TeamPanel } from '../features/team/TeamPanel'

/** The backend decides who may manage the team and says so in plain words. */
export default function TeamPage() {
  return (
    <>
      <PageHeader
        title="Team"
        description="Who can work in this workspace, and what they may do."
      />
      <Panel>
        <TeamPanel />
      </Panel>
    </>
  )
}
