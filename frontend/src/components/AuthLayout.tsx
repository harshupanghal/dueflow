import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ink } from '../theme/tokens'
import { Brand } from './Brand'
import { FlowArt } from './FlowArt'
import { Icon } from './Icon'
import type { IconName } from './Icon'
import { useTitle } from './useTitle'

interface Props {
  title: string
  hint?: ReactNode
  /** Set when the page only reports how something ended. */
  outcome?: 'success' | 'mail' | 'danger'
  children?: ReactNode
  /** The way to the neighbouring page. */
  other?: ReactNode
}

const PROMISES = [
  'Nothing is sent to a buyer without approval.',
  'Nothing read from a paper counts until a person confirms it.',
  'What is not known is shown as not known.',
]

const OUTCOMES: Record<NonNullable<Props['outcome']>, [IconName, string]> = {
  success: ['success', 'success.main'],
  mail: ['mail', 'primary.main'],
  danger: ['danger', 'error.main'],
}

/** The frame for signing in, signing up and joining: the form on paper, the mark at work beside it. */
export function AuthLayout({ title, hint, outcome, children, other }: Props) {
  useTitle(title)
  return (
    <Box
      sx={{
        display: 'grid',
        gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'minmax(0, 1fr) minmax(0, 1fr)' },
        minHeight: '100dvh',
      }}
    >
      <Box
        sx={{
          display: 'flex',
          flexDirection: 'column',
          px: { xs: 4, sm: 10 },
          py: { xs: 5, sm: 8 },
          '& form': { display: 'grid', gap: 3 },
          '& form p': { mb: 0 },
          // A link of two words never breaks in the middle; a long address may.
          '& a': { whiteSpace: 'nowrap' },
        }}
      >
        <Box
          component={Link}
          to="/"
          aria-label="DueFlow home"
          sx={{ color: 'text.primary', textDecoration: 'none', alignSelf: 'flex-start' }}
        >
          <Brand onLight />
        </Box>
        <Box sx={{ width: '100%', maxWidth: 420, mx: 'auto', my: 'auto', py: 10 }}>
          {outcome && (
            <Icon
              name={OUTCOMES[outcome][0]}
              weight="duotone"
              sx={{ fontSize: 48, color: OUTCOMES[outcome][1], mb: 4 }}
            />
          )}
          <Typography
            variant="h4"
            component="h1"
            sx={{ fontSize: '2rem', letterSpacing: '-0.025em' }}
          >
            {title}
          </Typography>
          {hint && (
            <Typography
              component="div"
              color="textSecondary"
              sx={{ mt: 2, overflowWrap: 'anywhere', textWrap: 'pretty' }}
            >
              {hint}
            </Typography>
          )}
          <Box sx={{ mt: 8 }}>{children}</Box>
          {other && (
            <Typography component="div" color="textSecondary" sx={{ mt: 8 }}>
              {other}
            </Typography>
          )}
        </Box>
      </Box>
      <Box
        component="aside"
        sx={{
          display: { xs: 'none', md: 'flex' },
          flexDirection: 'column',
          justifyContent: 'center',
          gap: 12,
          bgcolor: ink.background,
          color: ink.text,
          overflow: 'hidden',
        }}
      >
        <FlowArt />
        <Box sx={{ px: 14, maxWidth: 640 }}>
          <Typography
            variant="h4"
            component="p"
            sx={{ fontSize: '2rem', letterSpacing: '-0.025em', textWrap: 'balance' }}
          >
            Many papers in. One clear answer out.
          </Typography>
          <Box
            component="ul"
            sx={{ listStyle: 'none', p: 0, mt: 6, mb: 0, display: 'grid', gap: 3 }}
          >
            {PROMISES.map((promise) => (
              <Box
                component="li"
                key={promise}
                sx={{ display: 'flex', gap: 3, alignItems: 'center', color: ink.muted }}
              >
                <Icon name="check" weight="bold" sx={{ fontSize: 18, color: ink.glow }} />
                {promise}
              </Box>
            ))}
          </Box>
        </Box>
      </Box>
    </Box>
  )
}
