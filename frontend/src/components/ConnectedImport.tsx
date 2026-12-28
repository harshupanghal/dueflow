import Button from '@mui/material/Button'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { useConnections } from '../api/useConnections'
import type { ConnectionKind } from '../api/useConnections'
import { SidePanel } from './SidePanel'

interface Props {
  kind: ConnectionKind
  /** What the button says and the panel is called: "Import from Zoho Books". */
  title: string
  hint?: ReactNode
  testId: string
  children: (close: () => void) => ReactNode
}

/** A way to bring records in from an outside account; shown only where that account is connected. */
export function ConnectedImport({ kind, title, hint, testId, children }: Props) {
  const { has } = useConnections()
  const [open, setOpen] = useState(false)
  const close = () => setOpen(false)
  if (!has(kind)) return null
  return (
    <>
      <Button variant="outlined" data-testid={testId} onClick={() => setOpen(true)}>
        {title}
      </Button>
      <SidePanel roomy open={open} title={title} hint={hint} onClose={close}>
        {children(close)}
      </SidePanel>
    </>
  )
}
