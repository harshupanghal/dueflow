import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { Icon } from '../../components/Icon'
import { StatusChip } from '../../components/StatusChip'
import { EASE } from './layout'
import type { Stage, StageRow } from './stages'

const still = {
  '@media (prefers-reduced-motion: reduce)': { transition: 'none', transform: 'none' },
}

/** What a step looks like in the product. Its parts settle one after another when it is shown. */
export function StageCard({ stage, shown }: { stage: Stage; shown: boolean }) {
  return (
    <Box
      aria-hidden="true"
      sx={{
        bgcolor: 'background.paper',
        borderRadius: 3,
        px: { xs: 4, sm: 7 },
        py: { xs: 3, sm: 5 },
        boxShadow: '0 24px 56px -32px rgba(14, 27, 51, 0.4)',
      }}
    >
      {stage.rows?.map((row, i) => (
        <Row key={row.detail} row={row} first={i === 0} at={i} shown={shown} />
      ))}
      {stage.message && <Message lines={stage.message} shown={shown} />}
    </Box>
  )
}

interface RowProps {
  row: StageRow
  first: boolean
  at: number
  shown: boolean
}

function Row({ row, first, at, shown }: RowProps) {
  return (
    <Box
      sx={{
        display: 'flex',
        alignItems: 'center',
        gap: 4,
        minHeight: 72,
        borderTop: first ? 0 : 1,
        borderColor: 'divider',
      }}
    >
      {row.icon && <Icon name={row.icon} sx={{ color: 'text.secondary' }} />}
      <Box sx={{ flexGrow: 1, minWidth: 0 }}>
        <Typography sx={{ fontWeight: 600 }}>{row.name}</Typography>
        <Typography variant="body2" color="textSecondary">
          {row.detail}
        </Typography>
      </Box>
      <Box
        sx={{
          opacity: shown ? 1 : 0,
          transform: shown ? 'none' : 'translateX(18px)',
          transition: `opacity 280ms, transform 480ms ${EASE}`,
          transitionDelay: shown ? `${260 + at * 170}ms` : '0ms',
          ...still,
        }}
      >
        <StatusChip kind={row.kind} label={row.status} />
      </Box>
    </Box>
  )
}

function Message({ lines, shown }: { lines: string[]; shown: boolean }) {
  return (
    <Box sx={{ minHeight: 288, display: 'flex', flexDirection: 'column', py: 2 }}>
      <Typography variant="body2" color="textSecondary">
        To the buyer
      </Typography>
      <Typography sx={{ fontWeight: 600, mb: 4 }}>A question about the invoice quantity</Typography>
      {lines.map((line, i) => (
        <Typography
          key={line}
          sx={{
            mb: 2,
            // Each line is written from left to right.
            clipPath: shown ? 'inset(0 0 0 0)' : 'inset(0 100% 0 0)',
            transition: shown ? 'clip-path 800ms linear' : 'none',
            transitionDelay: shown ? `${200 + i * 600}ms` : '0ms',
            '@media (prefers-reduced-motion: reduce)': { transition: 'none', clipPath: 'none' },
          }}
        >
          {line}
        </Typography>
      ))}
      <Box sx={{ mt: 'auto', pt: 4 }}>
        <StatusChip kind="warning" label="Waiting for the Owner’s approval" />
      </Box>
    </Box>
  )
}
