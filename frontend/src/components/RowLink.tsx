import Box from '@mui/material/Box'
import ButtonBase from '@mui/material/ButtonBase'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

const name = {
  color: 'text.primary',
  fontSize: 'inherit',
  fontWeight: 500,
  textDecoration: 'none',
  textAlign: 'left',
  // The whole row opens it: a real link or button, stretched over the row it is in.
  '&::after': { content: '""', position: 'absolute', inset: 0 },
  'tr:hover &': { color: 'primary.main' },
  '&:focus-visible': { outline: 'none' },
  '&:focus-visible::after': {
    outline: '2px solid',
    outlineColor: 'primary.main',
    outlineOffset: -2,
  },
} as const

interface Props {
  children: ReactNode
  /** A quieter second line. */
  detail?: ReactNode
  testId?: string
  /** Read out in place of the name, when the name alone does not say what opens. */
  ariaLabel?: string
}

/** What a row is about: a link to its page, or a button that opens it beside the list. */
export function RowLink(props: Props & ({ to: string } | { onOpen: () => void })) {
  const { children, detail, testId, ariaLabel } = props
  return (
    <>
      {'to' in props ? (
        <Box component={Link} to={props.to} aria-label={ariaLabel} data-testid={testId} sx={name}>
          {children}
        </Box>
      ) : (
        <ButtonBase
          disableRipple
          aria-label={ariaLabel}
          data-testid={testId}
          onClick={props.onOpen}
          sx={{ ...name, position: 'static', font: 'inherit' }}
        >
          {children}
        </ButtonBase>
      )}
      {detail && <Detail>{detail}</Detail>}
    </>
  )
}

/** The second, quieter line of a cell. */
export function Detail({ children }: { children: ReactNode }) {
  return (
    <Typography
      variant="body2"
      component="div"
      color="textSecondary"
      sx={{ fontSize: '0.8125rem' }}
    >
      {children}
    </Typography>
  )
}
