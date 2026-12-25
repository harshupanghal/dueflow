import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { Panel } from '../../components/Panel'
import { DocumentForm } from './DocumentForm'
import { DocumentItem } from './DocumentItem'
import type { Library } from './types'

/** The company's documents, those waiting for approval first. */
export function LibraryPanel() {
  const { state, data, error, reload } = useResource(
    () => api.get<Library>('/v1/knowledge/documents'),
    [],
  )
  const [changed, setChanged] = useState<Library | null>(null)
  const [adding, setAdding] = useState(false)
  const library = changed ?? data

  return (
    <Panel>
      <section aria-labelledby="library-title">
        <Stack
          direction="row"
          spacing={2}
          useFlexGap
          sx={{ alignItems: 'center', flexWrap: 'wrap', mb: 2 }}
        >
          <Typography id="library-title" variant="h6" component="h2" sx={{ flexGrow: 1 }}>
            Company documents
          </Typography>
          {library && !adding && (
            <Button variant="outlined" data-testid="document-add" onClick={() => setAdding(true)}>
              Add a document
            </Button>
          )}
        </Stack>
        {adding && library && (
          <DocumentForm
            audiences={library.audiences}
            onSaved={(saved) => {
              setAdding(false)
              setChanged(saved)
            }}
            onCancel={() => setAdding(false)}
          />
        )}
        <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
          {library?.documents.length === 0 && (
            <Typography data-testid="library-empty" sx={{ maxWidth: '75ch' }}>
              Add the policies and procedures people ask about. Search quotes a document once an
              Owner approved it.
            </Typography>
          )}
          <Box component="ul" sx={{ listStyle: 'none', m: 0, p: 0 }}>
            {library?.documents.map((d) => (
              <DocumentItem
                key={d.documentId}
                document={d}
                allowedActions={library.allowedActions}
                onChanged={setChanged}
              />
            ))}
          </Box>
        </DataRegion>
      </section>
    </Panel>
  )
}
