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
    <>
      {roles.map((role) => (
        <Box
          key={role}
          component="section"
          aria-label={documentLabel(role)}
          sx={{
            display: 'grid',
            columnGap: 8,
            rowGap: 2,
            gridTemplateColumns: { xs: 'minmax(0, 1fr)', lg: '180px minmax(0, 1fr)' },
            '& + &': { mt: 10 },
          }}
        >
          <Typography variant="subtitle1" component="h3" sx={{ pt: { lg: 3.5 } }}>
            {documentLabel(role)}
          </Typography>
          <Box component="ul" sx={{ listStyle: 'none', p: 0, m: 0 }}>
            {items
              .filter((i) => i.fieldKey.startsWith(`${role}.`))
              .map((item) => (
                <ValueRow key={item.fieldKey} item={item} {...row} />
              ))}
          </Box>
        </Box>
      ))}
    </>
  )
}
