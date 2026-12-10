import List from '@mui/material/List'
import ListItemButton from '@mui/material/ListItemButton'
import ListItemText from '@mui/material/ListItemText'
import Typography from '@mui/material/Typography'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, errorText } from '../../api/client'
import { ErrorLine } from '../../components/Field'

interface Waiting {
  approvalId: string
  caseId: string
  caseNumber: string
  buyerName: string
  requestedAt: string
}

/** Messages waiting for the Owner, oldest first. Review and approval happen on the case. */
export function ApprovalQueue() {
  const [items, setItems] = useState<Waiting[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .get<{ items: Waiting[] }>('/v1/approvals')
      .then((d) => setItems(d.items))
      .catch((e) => setError(errorText(e)))
  }, [])

  return (
    <>
      <ErrorLine message={error} />
      {items === null && !error && <p role="status">Loading approvals…</p>}
      {items?.length === 0 && <Typography>Nothing is waiting for approval.</Typography>}
      <List>
        {(items ?? []).map((a) => (
          <ListItemButton
            key={a.approvalId}
            component={Link}
            to={`/cases/${a.caseId}`}
            data-testid={`approval-item-${a.caseNumber}`}
          >
            <ListItemText
              primary={`${a.caseNumber} · ${a.buyerName}`}
              secondary={`Requested ${new Date(a.requestedAt).toLocaleString()}`}
            />
          </ListItemButton>
        ))}
      </List>
    </>
  )
}
