import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { useEffect, useState } from 'react'
import { EASE, HEADING, PAGE } from './layout'
import { StageCard } from './StageCard'
import { STAGES } from './stages'
import type { Stage } from './stages'
import { useOnScreen } from './useMotion'

/** How one stuck invoice is worked. On a wide screen the picture stays and follows the reading. */
export function Story() {
  const [at, setAt] = useState(0)
  return (
    <Box
      component="section"
      id="how"
      aria-labelledby="how-heading"
      sx={{ ...PAGE, py: { xs: 18, md: 26 }, scrollMarginTop: 56 }}
    >
      <Typography
        id="how-heading"
        variant="h4"
        component="h2"
        sx={{ ...HEADING, maxWidth: '18ch' }}
      >
        From a stuck invoice to a clear question
      </Typography>
      <Box
        sx={{
          display: 'grid',
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'minmax(0, 5fr) minmax(0, 6fr)' },
          columnGap: 24,
          mt: { xs: 10, md: 4 },
        }}
      >
        <Box component="ol" sx={{ listStyle: 'none', m: 0, p: 0 }}>
          {STAGES.map((stage, i) => (
            <Step key={stage.title} stage={stage} at={i} on={at === i} onReach={setAt} />
          ))}
        </Box>
        <Box sx={{ display: { xs: 'none', md: 'block' } }}>
          <Box sx={{ position: 'sticky', top: 'calc(50vh - 180px)', display: 'grid' }}>
            {STAGES.map((stage, i) => (
              <Box
                key={stage.title}
                sx={{
                  gridArea: '1 / 1',
                  opacity: at === i ? 1 : 0,
                  // The next picture comes from below, as the page does.
                  transform: at === i ? 'none' : `translateY(${i > at ? 48 : -48}px) scale(0.97)`,
                  transition: `opacity 260ms, transform 560ms ${EASE}`,
                  '@media (prefers-reduced-motion: reduce)': { transform: 'none' },
                }}
              >
                <StageCard stage={stage} shown={at === i} />
              </Box>
            ))}
          </Box>
        </Box>
      </Box>
    </Box>
  )
}

interface StepProps {
  stage: Stage
  at: number
  on: boolean
  onReach: (at: number) => void
}

function Step({ stage, at, on, onReach }: StepProps) {
  // Reached when the step crosses the middle of the window.
  const [ref, middle] = useOnScreen<HTMLLIElement>('-49% 0px -49% 0px')
  const [picture, seen] = useOnScreen<HTMLDivElement>('0px 0px -25% 0px')
  useEffect(() => {
    if (middle) onReach(at)
  }, [middle, at, onReach])
  return (
    <Box
      component="li"
      ref={ref}
      sx={{
        position: 'relative',
        display: 'grid',
        gridTemplateColumns: '40px minmax(0, 1fr)',
        columnGap: 5,
        alignContent: { md: 'center' },
        minHeight: { md: '56vh' },
        pb: { xs: 14, md: 0 },
        // The thread through the steps.
        '&:not(:last-of-type)::after': {
          content: '""',
          position: 'absolute',
          left: 19,
          top: { xs: 48, md: 'calc(50% + 40px)' },
          bottom: { xs: 8, md: 'calc(-50% + 64px)' },
          width: 2,
          bgcolor: 'divider',
        },
      }}
    >
      <Box
        aria-hidden="true"
        sx={{
          width: 40,
          height: 40,
          borderRadius: '50%',
          display: 'grid',
          placeItems: 'center',
          fontWeight: 600,
          color: { xs: 'primary.contrastText', md: on ? 'primary.contrastText' : 'text.secondary' },
          bgcolor: { xs: 'primary.main', md: on ? 'primary.main' : 'action.hover' },
          transition: 'background-color 320ms, color 320ms',
        }}
      >
        {at + 1}
      </Box>
      <div>
        <Typography variant="h5" component="h3" sx={{ pt: 0.5 }}>
          {stage.title}
        </Typography>
        <Typography color="textSecondary" sx={{ mt: 3, fontSize: '1.0625rem', maxWidth: '44ch' }}>
          {stage.text}
        </Typography>
      </div>
      <Box
        ref={picture}
        sx={{ display: { md: 'none' }, gridColumn: { xs: '1 / -1', sm: 2 }, mt: 6, zIndex: 1 }}
      >
        <StageCard stage={stage} shown={seen} />
      </Box>
    </Box>
  )
}
