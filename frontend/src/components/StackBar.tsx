import Box from '@mui/material/Box'

export interface Part {
  label: string
  /** The figure as the backend wrote it. */
  value: string
  color: string
}

interface Props {
  parts: Part[]
  height?: number
}

/** How a whole divides, at a glance. The widths are drawn from the figures; the figures themselves
 *  are written beside the bar and never worked out here. */
export function StackBar({ parts, height = 8 }: Props) {
  const shown = parts.filter((p) => Number(p.value) > 0)
  return (
    <Box
      role="img"
      aria-label={shown.map((p) => `${p.label} ${p.value}`).join(', ') || 'Nothing'}
      sx={{
        display: 'flex',
        gap: '2px',
        height,
        borderRadius: height / 2,
        overflow: 'hidden',
        bgcolor: shown.length ? undefined : 'divider',
      }}
    >
      {shown.map((p) => (
        <Box
          key={p.label}
          title={`${p.label}: ${p.value}`}
          sx={{ flex: `${Number(p.value)} 1 0`, minWidth: 3, bgcolor: p.color }}
        />
      ))}
    </Box>
  )
}
