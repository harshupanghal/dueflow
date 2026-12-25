import Box from '@mui/material/Box'
import ButtonBase from '@mui/material/ButtonBase'
import IconButton from '@mui/material/IconButton'
import Typography from '@mui/material/Typography'
import { useEffect, useState } from 'react'
import { Icon } from '../../components/Icon'
import { ink } from '../../theme/tokens'
import { CASES, ROWS } from './paperCases'
import { Papers } from './Papers'
import { useOnScreen, useStill } from './useMotion'

const DONE = ROWS.length + 2
const STEP = 520
const HOLD = 4200

/** Three papers are read row by row until they disagree. The visitor picks what goes wrong; left
 *  alone it goes on to the next one, and can be paused. */
export function PaperCheck() {
  const still = useStill()
  const [ref, onScreen] = useOnScreen<HTMLDivElement>()
  const [at, setAt] = useState(0)
  const [step, setStep] = useState(still ? DONE : 0)
  const [playing, setPlaying] = useState(!still)
  const paper = CASES[at]
  // The rows after the one that disagrees are not read: go straight to the answer.
  const next = step === paper.row + 1 ? ROWS.length + 1 : step + 1

  useEffect(() => {
    if (still || !onScreen) return
    if (step < DONE) {
      const timer = setTimeout(() => setStep(next), step === 0 ? 700 : STEP)
      return () => clearTimeout(timer)
    }
    if (!playing) return
    const timer = setTimeout(() => {
      setAt((at + 1) % CASES.length)
      setStep(0)
    }, HOLD)
    return () => clearTimeout(timer)
  }, [still, onScreen, playing, step, next, at])

  function choose(i: number) {
    setPlaying(false)
    setAt(i)
    setStep(still ? DONE : 0)
  }

  return (
    <Box ref={ref} data-testid="paper-check">
      <Box
        sx={{
          display: 'flex',
          flexWrap: { xs: 'wrap', sm: 'nowrap' },
          alignItems: 'center',
          gap: 1,
          mb: 4,
        }}
      >
        <Typography
          variant="body2"
          sx={{ color: ink.muted, mr: 1, flexBasis: { xs: '100%', sm: 'auto' } }}
        >
          What went wrong?
        </Typography>
        {CASES.map((c, i) => (
          <ButtonBase
            key={c.id}
            aria-pressed={i === at}
            data-testid={`paper-${c.id}`}
            onClick={() => choose(i)}
            sx={{
              px: 3,
              py: 1.5,
              borderRadius: 2,
              fontFamily: 'inherit',
              fontSize: '0.875rem',
              fontWeight: 500,
              color: i === at ? ink.text : ink.muted,
              bgcolor: i === at ? ink.hover : 'transparent',
              transition: 'background-color 200ms, color 200ms',
              '&:hover': { color: ink.text },
              '&.Mui-focusVisible': { outlineColor: ink.text },
            }}
          >
            {c.name}
          </ButtonBase>
        ))}
        {!still && (
          <IconButton
            aria-label={playing ? 'Pause' : 'Play'}
            onClick={() => setPlaying(!playing)}
            sx={{ ml: 'auto', color: ink.muted, '&:hover': { color: ink.text } }}
          >
            <Icon name={playing ? 'pause' : 'play'} weight="fill" sx={{ fontSize: 18 }} />
          </IconButton>
        )}
      </Box>
      <Papers paper={paper} step={step} />
    </Box>
  )
}
