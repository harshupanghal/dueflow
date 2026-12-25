import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { Link } from 'react-router-dom'
import { Brand } from '../../components/Brand'
import { FlowArt } from '../../components/FlowArt'
import { ink } from '../../theme/tokens'
import { HEADING, PAGE } from './layout'
import { StartButton } from './StartButton'
import { useOnScreen } from './useMotion'

/** The page's one request again, and the way out. */
export function FinalCall() {
  const [ref, seen] = useOnScreen<HTMLDivElement>('0px 0px -20% 0px')
  return (
    <Box sx={{ bgcolor: ink.background, color: ink.text, overflow: 'hidden' }}>
      <Box
        component="section"
        aria-labelledby="start-heading"
        ref={ref}
        sx={{
          ...PAGE,
          py: { xs: 18, md: 20 },
          display: 'grid',
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'minmax(0, 1fr) minmax(0, 520px)' },
          columnGap: 20,
          rowGap: 10,
          alignItems: 'center',
        }}
      >
        <div>
          <Typography id="start-heading" variant="h4" component="h2" sx={HEADING}>
            Begin with the invoice that is stuck today.
          </Typography>
          <Typography sx={{ color: ink.muted, fontSize: '1.0625rem', mt: 4, mb: 9 }}>
            Add its papers and see which line is holding it up.
          </Typography>
          <StartButton />
        </div>
        {/* Drawn again when it comes into view. */}
        <FlowArt key={seen ? 'seen' : 'waiting'} />
      </Box>
      <Box
        component="footer"
        sx={{
          ...PAGE,
          py: 8,
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          columnGap: 8,
          rowGap: 4,
          borderTop: `1px solid ${ink.hover}`,
          '& a': { color: ink.muted, textDecoration: 'none' },
          '& a:hover': { color: ink.text },
        }}
      >
        <Box sx={{ flexGrow: 1 }}>
          <Brand />
        </Box>
        <a href="#how">How it works</a>
        <a href="#questions">Questions</a>
        <Link to="/login">Sign in</Link>
        <Link to="/signup">Create your workspace</Link>
      </Box>
    </Box>
  )
}
