import Typography from '@mui/material/Typography'
import { ApprovalQueue } from '../features/approvals/ApprovalQueue'

/** The backend decides who may see the queue and says so in plain words. */
export default function ApprovalsPage() {
  return (
    <>
      <Typography variant="h5" component="h1">
        Approvals
      </Typography>
      <ApprovalQueue />
    </>
  )
}
