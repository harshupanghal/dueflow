import Chip from '@mui/material/Chip'
import { chips, roles } from '../theme/tokens'
import type { ChipKind } from '../theme/tokens'
import { Icon } from './Icon'

interface Props {
  kind: ChipKind
  label: string
}

/** "Not known" is an open ring; the others are filled. */
const weightOf = (kind: ChipKind) => (kind === 'neutral' ? 'bold' : 'fill')

/** A status shown as visible text plus a kind-specific icon, coloured from the theme tokens. One
 *  icon shape per kind, so the status never depends on colour alone (NFR11.2). */
export function StatusChip({ kind, label }: Props) {
  const colours = chips[kind]
  return (
    <Chip
      size="small"
      label={label}
      data-testid={`status-chip-${kind}`}
      icon={<Icon name={kind} weight={weightOf(kind)} data-testid={`status-icon-${kind}`} />}
      sx={{ bgcolor: colours.background, color: colours.text }}
    />
  )
}

/** The status alone, beside the text that explains it: the shape says it, a screen reader reads it. */
export function StatusIcon({ kind, label }: Props) {
  return (
    <Icon
      name={kind}
      weight={weightOf(kind)}
      titleAccess={label}
      sx={{ fontSize: 18, color: kind === 'neutral' ? 'text.secondary' : roles[kind].main }}
    />
  )
}
