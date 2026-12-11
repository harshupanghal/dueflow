import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { DocumentItem } from '../../api/types'
import { DocumentLink } from '../../components/DocumentLink'
import { Icon } from '../../components/Icon'
import { UploadRow } from './UploadRow'

interface Props {
  caseId: string
  type: string
  label: string
  accepts: string
  document?: DocumentItem
  disabled: boolean
  onDone: () => void
}

/** One document a case needs: either the file that is there, or the way to add it. */
export function DocumentSlot({ type, label, accepts, document, ...upload }: Props) {
  return (
    <Box
      data-testid={document ? `document-${type}` : `slot-${type}`}
      sx={{
        display: 'flex',
        flexDirection: 'column',
        gap: 3,
        p: 5,
        minWidth: 0,
        borderRadius: 3,
        border: 1,
        borderStyle: document ? 'solid' : 'dashed',
        borderColor: document ? 'divider' : 'text.secondary',
        bgcolor: document ? 'background.default' : 'background.paper',
      }}
    >
      <Box sx={{ display: 'flex', gap: 3, alignItems: 'center' }}>
        <Icon
          name={document ? 'check' : 'file'}
          sx={{ color: document ? 'success.main' : 'text.secondary' }}
        />
        <Box sx={{ minWidth: 0 }}>
          <Typography variant="subtitle1" component="h3">
            {label}
          </Typography>
          <Typography variant="caption" color="text.secondary">
            {document ? 'Added' : accepts}
          </Typography>
        </Box>
      </Box>
      {document ? (
        <Box sx={{ display: 'flex', gap: 3, flexWrap: 'wrap', justifyContent: 'space-between' }}>
          <Typography variant="body2" noWrap title={document.name} sx={{ minWidth: 0 }}>
            {document.name} ({document.pageCount} {document.pageCount === 1 ? 'page' : 'pages'})
          </Typography>
          <DocumentLink documentId={document.documentId} label={`Download ${document.name}`} />
        </Box>
      ) : (
        <UploadRow type={type} label={`${label} file`} {...upload} />
      )}
    </Box>
  )
}
