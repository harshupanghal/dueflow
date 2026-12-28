import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api/client'
import type { components } from '../api/schema'
import { useAction } from '../api/useAction'
import { ErrorLine, Field } from './Field'
import { QuietButton } from './QuietButton'
import { SidePanel } from './SidePanel'

type View = components['schemas']['GstNumberView']
export type Gst = View['gst']

interface Props {
  kind: 'buyer' | 'vendor'
  companyId: string
  companyName: string
  gst: Gst | undefined
  /** An account that can ask the register is connected. */
  canCheck: boolean
}

const STATUS = {
  active: 'active in the GST register',
  'not-active': 'not active in the GST register',
  'not-found': 'not in the GST register',
}

function Checked({ gst }: { gst: NonNullable<Gst> }) {
  if (!gst.status || !gst.checkedAt) return null
  const day = new Date(gst.checkedAt).toLocaleDateString()
  return (
    <Typography
      variant="body2"
      component="span"
      color={gst.status === 'active' ? 'textSecondary' : 'warning.main'}
    >
      {`${STATUS[gst.status]} on ${day}${gst.legalName ? `, as ${gst.legalName}` : ''}`}
    </Typography>
  )
}

/** The GST number of one company: added or changed here, and checked where an account for that is
 *  connected. */
export function GstNumber({ kind, companyId, companyName, gst: given, canCheck }: Props) {
  const [gst, setGst] = useState(given)
  const [typed, setTyped] = useState<string | null>(null)
  const { busy, error, run } = useAction()
  const path = `/v1/gst-numbers/${kind}/${companyId}`

  async function save(event: FormEvent) {
    event.preventDefault()
    const kept = await run(() => api.put<View>(path, { gstNumber: typed ?? '' }))
    if (!kept) return
    setGst(kept.gst)
    setTyped(null)
  }

  async function check() {
    const checked = await run(() => api.post<View>(`${path}/check`))
    if (checked) setGst(checked.gst)
  }

  return (
    <Box data-testid="gst-number">
      <Stack
        direction="row"
        useFlexGap
        sx={{ flexWrap: 'wrap', alignItems: 'center', columnGap: 2 }}
      >
        {gst && (
          <Typography variant="body2" component="span" color="textSecondary">
            GST number {gst.number}
          </Typography>
        )}
        {gst && <Checked gst={gst} />}
        <QuietButton
          aria-label={`${gst ? 'Change' : 'Add'} GST number of ${companyName}`}
          onClick={() => setTyped(gst?.number ?? '')}
        >
          {gst ? 'Change' : 'Add GST number'}
        </QuietButton>
        {gst && canCheck && (
          <QuietButton
            aria-label={`Check GST number of ${companyName}`}
            disabled={busy}
            onClick={() => void check()}
          >
            {busy ? 'Checking…' : 'Check in the register'}
          </QuietButton>
        )}
      </Stack>
      {typed === null && <ErrorLine message={error} />}
      <SidePanel
        open={typed !== null}
        title={`GST number of ${companyName}`}
        onClose={() => setTyped(null)}
      >
        <Stack component="form" spacing={4} onSubmit={(e) => void save(e)}>
          <Field
            label="GST number"
            testId="gst-input"
            autoComplete="off"
            value={typed ?? ''}
            onChange={(e) => setTyped(e.target.value)}
            helperText="15 letters and digits. Leave it empty to take it away."
          />
          <ErrorLine message={error} />
          <Button type="submit" variant="contained" data-testid="gst-save" disabled={busy}>
            Save
          </Button>
        </Stack>
      </SidePanel>
    </Box>
  )
}
