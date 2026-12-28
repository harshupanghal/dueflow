import Box from '@mui/material/Box'
import { useEffect, useState } from 'react'
import { useSession } from '../../api/session'
import { useCan } from '../../api/useCan'
import { useConnections } from '../../api/useConnections'
import type { ConnectionKind, Connections } from '../../api/useConnections'
import { DataRegion } from '../../components/DataRegion'
import { EmptyState } from '../../components/EmptyState'
import { SectionHeader } from '../../components/SectionHeader'
import { ConnectionRow } from './ConnectionRow'
import { KINDS } from './kinds'

/** Accounts outside DueFlow that this workspace reads from. */
export function ConnectionsPanel() {
  const { me } = useSession()
  const mayManage = useCan(me?.allowedActions, 'manage-sources')
  const { state, data, error, reload } = useConnections()
  const [view, setView] = useState<Connections | undefined>(undefined)
  useEffect(() => setView(data), [data])
  const connected = view?.connections ?? []
  const shown = (Object.keys(KINDS) as ConnectionKind[]).filter(
    (kind) => view?.available.includes(kind) || connected.some((c) => c.kind === kind),
  )

  return (
    <section aria-labelledby="connections-title">
      <SectionHeader
        id="connections-title"
        title="Connected accounts"
        underTab
        hint={
          mayManage
            ? 'Bring records in from programs you already use. Nothing is added until somebody chooses it.'
            : 'Bring records in from programs you already use. Only an Owner can connect one.'
        }
      />
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {view && shown.length === 0 ? (
          <EmptyState
            icon="link"
            testId="no-connections"
            title="No account can be connected yet."
            hint="Whoever runs this server has to set it up first."
          />
        ) : (
          <Box component="ul" sx={{ listStyle: 'none', p: 0, m: 0 }}>
            {shown.map((kind) => (
              <ConnectionRow
                key={kind}
                kind={kind}
                connection={connected.find((c) => c.kind === kind)}
                mayManage={mayManage}
                onChanged={setView}
              />
            ))}
          </Box>
        )}
      </DataRegion>
    </section>
  )
}
