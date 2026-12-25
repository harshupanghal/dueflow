import { useSession } from '../api/session'
import { PageHeader } from '../components/PageHeader'
import { PageTabs } from '../components/PageTabs'
import { AiProcessingSwitch } from '../features/team/AiProcessingSwitch'
import { TeamPanel } from '../features/team/TeamPanel'

/** The backend decides who may manage the team and says so in plain words. */
export default function TeamPage() {
  const { me } = useSession()
  return (
    <>
      <PageHeader
        title="Team"
        description="Who can work in this workspace, and what DueFlow may do for them."
      />
      <PageTabs
        label="Team"
        tabs={[
          { id: 'members', label: 'Members', content: <TeamPanel /> },
          {
            id: 'ai',
            label: 'AI processing',
            content: me && <AiProcessingSwitch initiallyOn={me.aiProcessingEnabled} />,
          },
        ]}
      />
    </>
  )
}
