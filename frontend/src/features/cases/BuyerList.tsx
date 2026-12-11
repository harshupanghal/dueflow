import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { Buyer } from '../../api/types'
import { Initials } from '../../components/Initials'

export function BuyerList({ buyers }: { buyers: Buyer[] }) {
  return (
    <Box component="ul" sx={{ listStyle: 'none', p: 0, my: 3, maxHeight: 260, overflow: 'auto' }}>
      {buyers.map((b) => (
        <Box component="li" key={b.buyerId} sx={{ display: 'flex', gap: 3, py: 2 }}>
          <Initials of={b.name} />
          <Box sx={{ minWidth: 0 }}>
            <Typography variant="subtitle2" noWrap>
              {b.name}
            </Typography>
            {b.contacts?.map((c) => (
              <Typography key={c.contactId} variant="caption" noWrap component="p" title={c.email}>
                {c.name}, {c.email}
              </Typography>
            ))}
          </Box>
        </Box>
      ))}
    </Box>
  )
}
