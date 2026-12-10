import Typography from '@mui/material/Typography'
import { TeamPanel } from '../features/team/TeamPanel'

/** The backend decides who may manage the team and says so in plain words. */
export default function TeamPage() {
  return (
    <>
      <Typography variant="h5" component="h1">
        Team
      </Typography>
      <TeamPanel />
    </>
  )
}
