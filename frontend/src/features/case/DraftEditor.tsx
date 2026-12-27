import Box from '@mui/material/Box'
import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import Typography from '@mui/material/Typography'
import type { ReactNode } from 'react'
import type { DocumentItem } from '../../api/types'
import { Field } from '../../components/Field'
import { fileSize } from './labels'
import type { useDraft } from './useDraft'

interface Props {
  text: ReturnType<typeof useDraft>
  documents: DocumentItem[]
  locked: boolean
  actions: ReactNode
}

/** The message a person writes, and which of the case's documents go with it. */
export function DraftEditor({ text, documents, locked, actions }: Props) {
  const toggle = (id: string, on: boolean) =>
    text.setAttached(on ? [...text.attached, id] : text.attached.filter((a) => a !== id))

  return (
    <div data-testid="draft">
      <Field
        label="Subject"
        testId="draft-subject"
        value={text.subject}
        disabled={locked}
        onChange={(e) => text.setSubject(e.target.value)}
      />
      <Field
        label="Message"
        testId="draft-body"
        multiline
        minRows={12}
        value={text.body}
        disabled={locked}
        onChange={(e) => text.setBody(e.target.value)}
      />
      {documents.length > 0 && (
        <Box component="fieldset" sx={{ border: 0, p: 0, mx: 0, my: 5, minWidth: 0 }}>
          <Typography component="legend" variant="subtitle2">
            Attach documents
          </Typography>
          <Typography variant="body2" color="textSecondary">
            The buyer receives the files you tick. Up to 5, and 15 MB together.
          </Typography>
          {documents.map((d) => (
            <FormControlLabel
              key={d.documentId}
              sx={{ display: 'flex', mr: 0 }}
              label={`${d.name}, ${fileSize(d.sizeBytes)}`}
              control={
                <Checkbox
                  checked={text.attached.includes(d.documentId)}
                  disabled={locked}
                  onChange={(e) => toggle(d.documentId, e.target.checked)}
                />
              }
            />
          ))}
        </Box>
      )}
      {actions}
    </div>
  )
}
