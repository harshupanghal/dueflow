import Box from '@mui/material/Box'
import type { CheckResult } from '../../api/types'
import { StatusChip } from '../../components/StatusChip'

/** How the run came out, before the detail. Counts only: the backend decided each outcome. */
export function CheckSummary({ results }: { results: CheckResult[] }) {
  const count = (outcome: string) => results.filter((r) => r.outcome === outcome).length
  const failed = count('fail')
  const passed = count('pass')
  const open = results.length - failed - passed
  return (
    <Box data-testid="check-summary" sx={{ display: 'flex', flexWrap: 'wrap', gap: 2, mt: 2 }}>
      {failed > 0 && <StatusChip kind="danger" label={`${failed} failed`} />}
      {open > 0 && <StatusChip kind="warning" label={`${open} need a look`} />}
      <StatusChip kind="success" label={`${passed} passed`} />
    </Box>
  )
}
