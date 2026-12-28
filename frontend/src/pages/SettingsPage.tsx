import { PageHeader } from '../components/PageHeader'
import { PageTabs } from '../components/PageTabs'
import { ConnectionsPanel } from '../features/connections/ConnectionsPanel'
import { ProfilePanel } from '../features/settings/ProfilePanel'
import { WorkspacePanel } from '../features/settings/WorkspacePanel'
import { SourcesPanel } from '../features/sources/SourcesPanel'

export default function SettingsPage() {
  return (
    <>
      <PageHeader title="Settings" description="You, this workspace, and what it reads from." />
      <PageTabs
        label="Settings"
        tabs={[
          { id: 'profile', label: 'Profile', content: <ProfilePanel /> },
          { id: 'workspace', label: 'Workspace', content: <WorkspacePanel /> },
          { id: 'sources', label: 'Data sources', content: <SourcesPanel /> },
          { id: 'accounts', label: 'Connected accounts', content: <ConnectionsPanel /> },
        ]}
      />
    </>
  )
}
