import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { ValueItem } from '../../api/types'
import { documentLabel } from './labels'
import { ValueRow } from './ValueRow'
import type { SaveAction } from './ValueRow'

interface Props {
  items: ValueItem[]
  canEdit: boolean
  busy: boolean
  onSave: (item: ValueItem, action: SaveAction, value?: string) => void
}

/** Values under the document they came from, in the order the backend lists them. */
export function ValueGroups({ items, ...row }: Props) {
  const roles = [...new Set(items.map((i) => i.fieldKey.split('.')[0]))]
  return (
    <Box
      sx={{
        display: 'grid',
        gap: 5,
        my: 4,
        alignItems: 'start',
        gridTemplateColumns: { xs: 'minmax(0, 1fr)', lg: 'repeat(2, minmax(0, 1fr))' },
      }}
    >
      {roles.map((role) => (
        <Box
          key={role}
          sx={{ border: 1, borderColor: 'divider', borderRadius: 3, overflow: 'hidden' }}
        >
          <Typography
            variant="subtitle1"
            component="h3"
            sx={{ px: 5, py: 3, bgcolor: 'background.default' }}
          >
            {documentLabel(role)}
          </Typography>
          <Box component="ul" sx={{ listStyle: 'none', px: 5, py: 0, m: 0 }}>
            {items
              .filter((i) => i.fieldKey.startsWith(`${role}.`))
              .map((item) => (
                <ValueRow key={item.fieldKey} item={item} {...row} />
              ))}
          </Box>
        </Box>
      ))}
    </Box>
  )
}
