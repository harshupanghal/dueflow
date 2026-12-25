import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import { KINDS } from './types'
import type { SourceKind, Sources } from './types'

export function SourceForm({ onAdded }: { onAdded: (sources: Sources) => void }) {
  const [kind, setKind] = useState<SourceKind>('stock')
  const [name, setName] = useState('')
  const [url, setUrl] = useState('')
  const { busy, error, run } = useAction()

  async function add(event: FormEvent) {
    event.preventDefault()
    const added = await run(() =>
      api.post<Sources>('/v1/sources', { name: name.trim(), kind, url: url.trim() }),
    )
    if (added) onAdded(added)
  }

  return (
    <Stack component="form" spacing={4} onSubmit={(e) => void add(e)}>
      <Field
        select
        label="What the sheet holds"
        testId="source-kind"
        value={kind}
        onChange={(e) => setKind(e.target.value as SourceKind)}
        helperText={`Its first row names the columns: ${KINDS[kind].columns}`}
      >
        {Object.entries(KINDS).map(([value, { label }]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </Field>
      <Field
        label="Name"
        testId="source-name"
        placeholder="Store room sheet"
        value={name}
        onChange={(e) => setName(e.target.value)}
      />
      <Field
        label="Link"
        testId="source-url"
        type="url"
        placeholder="https://docs.google.com/spreadsheets/…"
        autoComplete="off"
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        helperText="In Google Sheets: Share, then “Anyone with the link” as Viewer, then Copy link."
      />
      <Button
        type="submit"
        variant="contained"
        size="large"
        data-testid="source-save"
        disabled={busy || name.trim() === '' || url.trim() === ''}
      >
        {busy ? 'Reading the sheet…' : 'Read and link'}
      </Button>
      <ErrorLine message={error} />
      <Typography variant="body2" color="textSecondary">
        Anyone who has such a link can open the sheet, so share only what may be seen. DueFlow never
        shows the link again.
      </Typography>
    </Stack>
  )
}
