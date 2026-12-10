import Chip from '@mui/material/Chip'
import SvgIcon from '@mui/material/SvgIcon'
import { chips } from '../theme/tokens'
import type { ChipKind } from '../theme/tokens'

// One icon shape per kind, so the status never depends on colour alone (NFR11.2). Paths are the
// Material Design icons (check circle, warning, error, info, ring), drawn with SvgIcon.
const ICON_PATHS: Record<ChipKind, string> = {
  success:
    'M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z',
  warning: 'M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z',
  danger:
    'M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-2h2v2zm0-4h-2V7h2v6z',
  info: 'M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-6h2v6zm0-8h-2V7h2v2z',
  neutral:
    'M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.42 0-8-3.58-8-8s3.58-8 8-8 8 3.58 8 8-3.58 8-8 8z',
}

interface Props {
  kind: ChipKind
  label: string
}

/** A status shown as visible text plus a kind-specific icon, coloured from the theme tokens. */
export function StatusChip({ kind, label }: Props) {
  const colours = chips[kind]
  return (
    <Chip
      size="small"
      label={label}
      data-testid={`status-chip-${kind}`}
      icon={
        <SvgIcon aria-hidden="true" data-testid={`status-icon-${kind}`}>
          <path d={ICON_PATHS[kind]} />
        </SvgIcon>
      }
      sx={{
        bgcolor: colours.background,
        color: colours.text,
        fontWeight: 500,
        '& .MuiChip-icon': { color: 'inherit' },
      }}
    />
  )
}
