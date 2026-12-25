import { money } from '../../components/money'
import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import type { PaymentMatch } from './types'

/** Which case got how much of a split receipt, and what is not given to any case yet. */
export function SplitShares({ match }: { match: PaymentMatch }) {
  return (
    <Box data-testid="split-shares">
      {(match.allocations ?? []).map((s) => (
        <Typography key={s.caseId} variant="body2">
          <Link to={`/cases/${s.caseId}`}>{s.caseNumber}</Link> {money(s.amount)}
        </Typography>
      ))}
      {match.unallocated && match.unallocated !== '0.00' && (
        <Typography variant="body2" color="textSecondary">
          Not allocated: {match.unallocated}
        </Typography>
      )}
    </Box>
  )
}
