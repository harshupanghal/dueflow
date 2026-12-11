import Box from '@mui/material/Box'

/** A round mark with the first two letters of a name or address; decoration beside the full text. */
export function Initials({ of }: { of: string }) {
  return (
    <Box
      aria-hidden="true"
      sx={{
        display: 'grid',
        placeItems: 'center',
        width: 36,
        height: 36,
        flexShrink: 0,
        borderRadius: '50%',
        bgcolor: 'primary.main',
        color: 'primary.contrastText',
        fontSize: '0.8125rem',
        fontWeight: 600,
        textTransform: 'uppercase',
      }}
    >
      {of.replace(/[^a-z0-9]/gi, '').slice(0, 2)}
    </Box>
  )
}
