import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Link from '@mui/material/Link'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { useCan } from '../../api/useCan'
import { QuietButton } from '../../components/QuietButton'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { count } from '../../components/count'
import { Icon } from '../../components/Icon'
import { StatusChip } from '../../components/StatusChip'
import type { Library, LibraryDocument } from './types'
import { AUDIENCES, KINDS, STATES } from './words'

interface Props {
  document: LibraryDocument
  allowedActions: Library['allowedActions']
  onChanged: (library: Library) => void
}

/** One document: what it is, who stands behind it, and what this person may do with it. */
export function DocumentItem({ document: d, allowedActions, onChanged }: Props) {
  const [asking, setAsking] = useState<'approve' | 'remove' | null>(null)
  const canApprove = useCan(allowedActions, 'approve') && d.state === 'waiting'
  const canRemove = useCan(allowedActions, 'remove')
  const [kind, label] = STATES[d.state]
  const url = `/v1/knowledge/documents/${d.documentId}`

  return (
    <Box
      component="li"
      data-testid="company-document"
      sx={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: 3,
        py: 4,
        borderTop: 1,
        borderColor: 'divider',
        overflowWrap: 'anywhere',
      }}
    >
      <Icon name="file" sx={{ color: 'text.secondary', alignSelf: 'flex-start', mt: 0.5 }} />
      <Box sx={{ flex: '1 1 320px', minWidth: 0 }}>
        <Stack
          direction="row"
          spacing={2}
          useFlexGap
          sx={{ alignItems: 'center', flexWrap: 'wrap' }}
        >
          <Typography component="h3" sx={{ fontWeight: 600 }}>
            {d.title}
          </Typography>
          <StatusChip kind={kind} label={label} />
        </Stack>
        <Typography variant="body2" color="textSecondary">
          {KINDS[d.kind]}, {count(d.pageCount, 'page')}, {AUDIENCES[d.audience].toLowerCase()}.{' '}
          {d.approvedOn
            ? `Approved ${d.approvedOn}${d.approvedBy ? ` by ${d.approvedBy}` : ''}.`
            : `Added ${d.addedOn}${d.addedBy ? ` by ${d.addedBy}` : ''}.`}
        </Typography>
        {d.unreadPages.length > 0 && (
          <Typography variant="body2">
            No text could be read on page {d.unreadPages.join(', ')}, so search cannot find it.
          </Typography>
        )}
        <Link variant="body2" href={`${url}/file`} download>
          {d.fileName}
        </Link>
      </Box>
      <Stack direction="row" spacing={2}>
        {canApprove && (
          <Button
            size="small"
            variant="outlined"
            aria-label={`Approve ${d.title}`}
            data-testid="document-approve"
            onClick={() => setAsking('approve')}
          >
            Approve
          </Button>
        )}
        {canRemove && (
          <QuietButton
            aria-label={`Remove ${d.title}`}
            data-testid="document-remove"
            onClick={() => setAsking('remove')}
          >
            Remove
          </QuietButton>
        )}
      </Stack>
      <ConfirmDialog
        open={asking === 'approve'}
        title="Approve this document?"
        effect={
          d.replacesCurrent
            ? `Search will quote ${d.title} from now on, in place of the approved document of the same title. The old one stays in the list.`
            : `Search will quote ${d.title} from now on. Open the file first to check that it is the right version.`
        }
        confirmLabel="Approve"
        onConfirm={async () => onChanged(await api.post<Library>(`${url}/approval`))}
        onClose={() => setAsking(null)}
      />
      <ConfirmDialog
        open={asking === 'remove'}
        title="Remove this document?"
        effect={`${d.fileName} will be deleted and cannot be brought back. Search will no longer find it.`}
        confirmLabel="Remove document"
        onConfirm={async () => onChanged(await api.del<Library>(url))}
        onClose={() => setAsking(null)}
      />
    </Box>
  )
}
