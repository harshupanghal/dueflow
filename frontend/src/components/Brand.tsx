import Box from '@mui/material/Box'
import SvgIcon from '@mui/material/SvgIcon'
import Typography from '@mui/material/Typography'

/** The mark is two agreeing lines and a tick: documents that match. */
export function Brand({ onLight = false }: { onLight?: boolean }) {
  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
      <SvgIcon aria-hidden="true" viewBox="0 0 32 32" sx={{ fontSize: 30 }}>
        <rect width="32" height="32" rx="8" fill={onLight ? '#1D4ED8' : '#FFFFFF'} />
        <path
          d="M8 11h12M8 16h8M16 22l3 3 6-8"
          fill="none"
          stroke={onLight ? '#FFFFFF' : '#1D4ED8'}
          strokeWidth="2.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </SvgIcon>
      <Typography variant="h6" component="strong">
        DueFlow
      </Typography>
    </Box>
  )
}
