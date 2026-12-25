import Box from '@mui/material/Box'
import Skeleton from '@mui/material/Skeleton'

const ROWS = 6

/** Rows on their way: the shape of the list a person is about to read. */
export function TableSkeleton() {
  return (
    <Box role="status" aria-busy="true" aria-label="Loading" data-testid="data-loading">
      {Array.from({ length: ROWS }, (_, i) => (
        <Box
          key={i}
          sx={{ display: 'flex', gap: 8, py: 4, borderBottom: 1, borderColor: 'divider' }}
        >
          <Skeleton variant="rounded" height={14} sx={{ width: `${30 - (i % 3) * 5}%` }} />
          <Skeleton variant="rounded" height={14} sx={{ flexGrow: 1 }} />
          <Skeleton variant="rounded" height={14} sx={{ width: '12%' }} />
        </Box>
      ))}
    </Box>
  )
}
