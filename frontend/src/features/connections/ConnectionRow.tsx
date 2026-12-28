import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import type { Connection, ConnectionKind, Connections } from '../../api/useConnections'
import { useAction } from '../../api/useAction'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { day } from '../../components/day'
import { ErrorLine } from '../../components/Field'
import { Icon } from '../../components/Icon'
import { QuietButton } from '../../components/QuietButton'
import { SidePanel } from '../../components/SidePanel'
import { KeyForm } from './KeyForm'
import { KINDS } from './kinds'
import { leaveFor } from './leaveFor'
import { TallyKey } from './TallyKey'
import { ZohoCompanyChoice } from './ZohoCompanyChoice'

interface Props {
  kind: ConnectionKind
  connection: Connection | undefined
  mayManage: boolean
  onChanged: (view: Connections) => void
}

/** One kind of account: what it brings, whether it is connected, and connecting it. */
export function ConnectionRow({ kind, connection, mayManage, onChanged }: Props) {
  const { busy, error, run } = useAction()
  const [removing, setRemoving] = useState(false)
  const [typing, setTyping] = useState(false)
  const { name, brings, fields } = KINDS[kind]

  async function connect() {
    if (fields || kind === 'tally') return setTyping(true)
    const page = await run(() => api.post<{ url: string }>('/v1/connections/zoho/sign-in'))
    if (page) leaveFor(page.url)
  }

  return (
    <Box
      component="li"
      data-testid={`connection-${kind}`}
      sx={{
        display: 'flex',
        flexWrap: 'wrap',
        gap: 3,
        py: 5,
        borderTop: 1,
        borderColor: 'divider',
        overflowWrap: 'anywhere',
      }}
    >
      <Icon name="link" sx={{ display: { xs: 'none', sm: 'block' }, color: 'text.secondary' }} />
      <Box sx={{ flex: '1 1 320px', minWidth: 0 }}>
        <Typography component="h3" sx={{ fontWeight: 600 }}>
          {name}
        </Typography>
        <Typography variant="body2" color="textSecondary" sx={{ maxWidth: '60ch' }}>
          {brings}
        </Typography>
        {connection && (
          <Typography variant="body2" role="status" sx={{ mt: 1 }}>
            {kind === 'tally'
              ? connection.lastUsedAt
                ? `Tally last sent something on ${day(connection.lastUsedAt)}.`
                : 'The key is made. Tally has sent nothing yet.'
              : `Connected to ${connection.label} since ${day(connection.addedAt)}.`}
          </Typography>
        )}
        {connection?.lastProblem && (
          <Typography variant="body2" color="error">
            {connection.lastProblem}
          </Typography>
        )}
        {connection && kind === 'zoho' && mayManage && (
          <ZohoCompanyChoice current={connection.label} onChanged={onChanged} />
        )}
        <ErrorLine message={error} />
      </Box>
      {mayManage && (
        <Box>
          <Button
            size="small"
            variant="outlined"
            disabled={busy}
            aria-label={`${connection ? 'Connect again to' : 'Connect'} ${name}`}
            data-testid={`connect-${kind}`}
            onClick={() => void connect()}
          >
            {connection ? 'Connect again' : 'Connect'}
          </Button>
          {connection && (
            <QuietButton aria-label={`Remove ${name}`} onClick={() => setRemoving(true)}>
              Remove
            </QuietButton>
          )}
        </Box>
      )}
      <SidePanel open={typing} title={`Connect ${name}`} onClose={() => setTyping(false)}>
        {kind === 'tally' ? (
          <TallyKey replaces={Boolean(connection)} onConnected={onChanged} />
        ) : (
          <KeyForm
            kind={kind}
            onConnected={(view) => {
              setTyping(false)
              onChanged(view)
            }}
          />
        )}
      </SidePanel>
      <ConfirmDialog
        open={removing}
        title={`Remove ${name}?`}
        effect="DueFlow forgets the keys to this account. Everything already brought in stays."
        confirmLabel="Remove account"
        onConfirm={async () => onChanged(await api.del<Connections>(`/v1/connections/${kind}`))}
        onClose={() => setRemoving(false)}
      />
    </Box>
  )
}
