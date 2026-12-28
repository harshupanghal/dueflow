import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { DocumentItem } from '../../api/types'
import { DocumentLink } from '../../components/DocumentLink'
import { Icon } from '../../components/Icon'
import { EInvoice } from './EInvoice'
import { UploadRow } from './UploadRow'

interface Props {
  caseId: string
  buyerId: string
  type: string
  label: string
  accepts: string
  document?: DocumentItem
  disabled: boolean
  onDone: () => void
}

/** One document a case needs: either the file that is there, or the way to add it. */
export function DocumentSlot({ type, label, accepts, document, buyerId, ...upload }: Props) {
  return (
    <Box
      component="li"
      data-testid={document ? `document-${type}` : `slot-${type}`}
      sx={{
        display: 'grid',
        gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '260px minmax(0, 1fr)' },
        columnGap: 6,
        rowGap: 3,
        alignItems: 'center',
        minHeight: 84,
        py: 4,
        borderTop: 1,
        borderColor: 'divider',
      }}
    >
      <Box sx={{ display: 'flex', gap: 3, alignItems: 'center' }}>
        <Icon
          name={document ? 'check' : 'file'}
          sx={{ color: document ? 'success.main' : 'text.secondary' }}
        />
        <Box sx={{ minWidth: 0 }}>
          <Typography variant="subtitle2" component="h3">
            {label}
          </Typography>
          <Typography variant="body2" color="textSecondary">
            {document ? 'Added' : accepts}
          </Typography>
        </Box>
      </Box>
      {document ? (
        <Box sx={{ display: 'flex', gap: 4, alignItems: 'center' }}>
          <Typography
            variant="body2"
            noWrap
            title={document.name}
            sx={{ minWidth: 0, flexGrow: 1 }}
          >
            {document.name} ({document.pageCount} {document.pageCount === 1 ? 'page' : 'pages'})
          </Typography>
          {type === 'invoice' && document.name.toLowerCase().endsWith('.pdf') && (
            <EInvoice documentId={document.documentId} buyerId={buyerId} />
          )}
          <DocumentLink documentId={document.documentId} label={`Download ${document.name}`} />
        </Box>
      ) : (
        <UploadRow type={type} label={`${label} file`} {...upload} />
      )}
    </Box>
  )
}
