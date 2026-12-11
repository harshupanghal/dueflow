import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { Icon } from '../../components/Icon'

const STEPS = ['Documents', 'Values', 'Checks', 'Message', 'Sent']
// How many steps are behind a case in each state.
const DONE: Record<string, number> = {
  new: 0,
  'documents-ready': 1,
  'values-review': 1,
  'ready-for-checks': 2,
  'checks-complete': 3,
  'awaiting-approval': 3,
  sent: 5,
  accepted: 5,
  closed: 5,
}

export function CaseProgress({ state }: { state: string }) {
  const done = DONE[state] ?? 0
  return (
    <Box
      component="ol"
      aria-label="Case progress"
      sx={{ display: 'flex', gap: 2, listStyle: 'none', p: 0, m: 0, mb: 6 }}
    >
      {STEPS.map((step, i) => (
        <Box
          component="li"
          key={step}
          aria-current={i === done ? 'step' : undefined}
          sx={{
            flex: 1,
            minWidth: 0,
            borderTop: 4,
            borderColor: i <= done ? 'primary.main' : 'divider',
            pt: 2,
            color: i <= done ? 'text.primary' : 'text.secondary',
          }}
        >
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
            <Box
              aria-hidden="true"
              sx={{
                display: { xs: 'none', sm: 'grid' },
                placeItems: 'center',
                width: 28,
                height: 28,
                flexShrink: 0,
                borderRadius: '50%',
                fontSize: '0.8125rem',
                fontWeight: 600,
                border: 1,
                borderColor: i <= done ? 'primary.main' : 'divider',
                bgcolor: i < done ? 'primary.main' : 'background.paper',
                color: i < done ? 'primary.contrastText' : 'inherit',
              }}
            >
              {i < done ? <Icon name="check" sx={{ fontSize: 16 }} /> : i + 1}
            </Box>
            <Typography
              variant="body2"
              noWrap
              sx={{
                fontWeight: i === done ? 600 : 400,
                fontSize: { xs: '0.75rem', sm: undefined },
              }}
            >
              {step}
            </Typography>
          </Box>
        </Box>
      ))}
    </Box>
  )
}
