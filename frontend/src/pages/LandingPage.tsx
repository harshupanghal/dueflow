import Box from '@mui/material/Box'
import { Navigate } from 'react-router-dom'
import { useSession } from '../api/session'
import { useTitle } from '../components/useTitle'
import { Answers } from '../features/landing/Answers'
import { FinalCall } from '../features/landing/FinalCall'
import { Hero } from '../features/landing/Hero'
import { LandingHeader } from '../features/landing/LandingHeader'
import { Modules } from '../features/landing/Modules'
import { Questions } from '../features/landing/Questions'
import { Story } from '../features/landing/Story'

export default function LandingPage() {
  const { me } = useSession()
  useTitle(null)
  if (me) return <Navigate to="/cases" replace />
  return (
    <Box sx={{ bgcolor: 'background.paper' }}>
      <LandingHeader />
      <Hero />
      <Answers />
      <Story />
      <Modules />
      <Questions />
      <FinalCall />
    </Box>
  )
}
