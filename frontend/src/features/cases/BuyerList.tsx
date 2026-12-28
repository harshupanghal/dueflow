import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { Buyer } from '../../api/types'
import { useConnections } from '../../api/useConnections'
import { EmptyState } from '../../components/EmptyState'
import { GstNumber } from '../../components/GstNumber'
import { Initials } from '../../components/Initials'

export function BuyerList({ buyers }: { buyers: Buyer[] }) {
  const { has } = useConnections()
  if (buyers.length === 0)
    return (
      <EmptyState
        icon="team"
        title="No buyers yet."
        hint="Add the companies you invoice, then the person there who receives your messages."
        testId="buyers-empty"
      />
    )
  return (
    <Box component="ul" sx={{ listStyle: 'none', p: 0, m: 0 }}>
      {buyers.map((b) => (
        <Box
          component="li"
          key={b.buyerId}
          sx={{ display: 'flex', gap: 4, py: 4, borderTop: 1, borderColor: 'divider' }}
        >
          <Initials of={b.name} />
          <Box sx={{ minWidth: 0 }}>
            <Typography variant="subtitle2" noWrap>
              {b.name}
            </Typography>
            {b.contacts?.length ? (
              b.contacts.map((c) => (
                <Typography
                  key={c.contactId}
                  variant="body2"
                  color="textSecondary"
                  noWrap
                  title={c.email}
                >
                  {c.name}, {c.email}
                </Typography>
              ))
            ) : (
              <Typography variant="body2" color="textSecondary">
                No contact yet
              </Typography>
            )}
            <GstNumber
              kind="buyer"
              companyId={b.buyerId}
              companyName={b.name}
              gst={b.gst}
              canCheck={has('gst-check')}
            />
          </Box>
        </Box>
      ))}
    </Box>
  )
}
