import Box from '@mui/material/Box'
import ButtonBase from '@mui/material/ButtonBase'
import Typography from '@mui/material/Typography'
import { Icon } from './Icon'
import { Initials } from './Initials'

interface Props {
  name: string
  /** The person's role there, and anything else worth knowing before choosing. */
  detail: string
  /** Said instead of the arrow, e.g. "Join". */
  action?: string
  busy: boolean
  testId: string
  /** Left out for a workspace that cannot be opened. */
  onChoose?: () => void
}

/** One workspace to go into. */
export function WorkspaceRow({ name, detail, action, busy, testId, onChoose }: Props) {
  return (
    <ButtonBase
      onClick={onChoose}
      disabled={busy || !onChoose}
      data-testid={testId}
      sx={{
        width: '100%',
        justifyContent: 'flex-start',
        textAlign: 'left',
        gap: 3,
        px: 2,
        py: 3,
        borderRadius: 2,
        fontFamily: 'inherit',
        '&:hover': { bgcolor: 'action.hover' },
        '&:hover .go': { transform: 'translateX(3px)' },
      }}
    >
      <Initials of={name} />
      <Box component="span" sx={{ flexGrow: 1, minWidth: 0 }}>
        <Typography component="span" noWrap sx={{ display: 'block', fontWeight: 600 }}>
          {name}
        </Typography>
        <Typography component="span" variant="body2" color="textSecondary">
          {detail}
        </Typography>
      </Box>
      {action ? (
        <Typography component="span" sx={{ color: 'primary.main', fontWeight: 600 }}>
          {action}
        </Typography>
      ) : (
        onChoose && (
          <Icon
            name="forward"
            className="go"
            sx={{ fontSize: 18, transition: 'transform 200ms' }}
          />
        )
      )}
    </ButtonBase>
  )
}
