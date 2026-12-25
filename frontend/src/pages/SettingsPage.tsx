import { PageHeader } from '../components/PageHeader'
import { PageTabs } from '../components/PageTabs'
import { ProfilePanel } from '../features/settings/ProfilePanel'
import { WorkspacePanel } from '../features/settings/WorkspacePanel'
import { SourcesPanel } from '../features/sources/SourcesPanel'

export default function SettingsPage() {
  return (
    <>
      <PageHeader title="Settings" description="You, this workspace, and the sheets it reads." />
      <PageTabs
        label="Settings"
        tabs={[
          { id: 'profile', label: 'Profile', content: <ProfilePanel /> },
          { id: 'workspace', label: 'Workspace', content: <WorkspacePanel /> },
          { id: 'sources', label: 'Data sources', content: <SourcesPanel /> },
        ]}
      />
    </>
  )
}
