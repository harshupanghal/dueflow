import Box from '@mui/material/Box'
import SvgIcon from '@mui/material/SvgIcon'
import type { SvgIconProps } from '@mui/material/SvgIcon'
import Typography from '@mui/material/Typography'
import { useId } from 'react'

/** The mark: a D in which two papers come in and one answer comes out. It takes the text colour. */
export function LogoMark(props: SvgIconProps) {
  const cut = useId()
  return (
    <SvgIcon aria-hidden="true" viewBox="0 0 32 32" {...props}>
      <mask id={cut}>
        <rect width="32" height="32" fill="#fff" />
        <path
          d="M0 10.8h7c5 0 5 5.2 10 5.2h6.5M0 21.2h7c5 0 5-5.2 10-5.2"
          fill="none"
          stroke="#000"
          strokeWidth="3.2"
          strokeLinecap="round"
        />
      </mask>
      <path mask={`url(#${cut})`} d="M6 3h9a13 13 0 0 1 0 26H6a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3z" />
    </SvgIcon>
  )
}

/** The mark and the name. */
export function Brand({ onLight = false }: { onLight?: boolean }) {
  return (
    <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
      <LogoMark sx={{ fontSize: 30, color: onLight ? 'primary.main' : 'inherit' }} />
      <Typography
        component="strong"
        sx={{ fontSize: '1.1875rem', fontWeight: 600, letterSpacing: '-0.025em', lineHeight: 1 }}
      >
        DueFlow
      </Typography>
    </Box>
  )
}
