import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { useResource } from '../../api/useResource'
import { DataRegion } from '../../components/DataRegion'
import { DocumentForm } from './DocumentForm'
import { DocumentItem } from './DocumentItem'
import type { Library } from './types'
import { SectionHeader } from '../../components/SectionHeader'
import { SidePanel } from '../../components/SidePanel'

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
    <section aria-labelledby="library-title">
      <SectionHeader
        id="library-title"
        underTab
        hint="Search quotes a document once an Owner has approved it."
        title="Company documents"
        action={
          library && (
            <Button variant="outlined" data-testid="document-add" onClick={() => setAdding(true)}>
              Add a document
            </Button>
          )
        }
      />
      <DataRegion state={state} error={error} onRetry={reload} emptyPrompt={null}>
        {library?.documents.length === 0 && (
          <Typography data-testid="library-empty" sx={{ maxWidth: '75ch' }}>
            Add the policies and procedures people ask about. Search quotes a document once an Owner
            approved it.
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
      <SidePanel open={adding} title="Add a document" onClose={() => setAdding(false)}>
        {library && (
          <DocumentForm
            audiences={library.audiences}
            onSaved={(saved) => {
              setAdding(false)
              setChanged(saved)
            }}
            onCancel={() => setAdding(false)}
          />
        )}
      </SidePanel>
    </section>
  )
}
