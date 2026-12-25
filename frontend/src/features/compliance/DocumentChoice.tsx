import Box from '@mui/material/Box'
import Checkbox from '@mui/material/Checkbox'
import FormControlLabel from '@mui/material/FormControlLabel'
import FormGroup from '@mui/material/FormGroup'
import Typography from '@mui/material/Typography'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine } from '../../components/Field'
import type { CaseChecks, DocumentType } from './types'
import { DOCUMENTS } from '../../components/recordWords'

interface Props {
  checks: CaseChecks
  query: string // the period shown, checked again after a change
  onChanged: (checks: CaseChecks) => void
}

/** Which documents every case should hold. A person decides; until then all four are looked for. */
export function DocumentChoice({ checks, query, onChanged }: Props) {
  const { busy, error, run } = useAction()
  const required = checks.requiredDocuments

  async function toggle(kind: DocumentType) {
    const documents = required.includes(kind)
      ? required.filter((d) => d !== kind)
      : [...required, kind]
    const saved = await run(async () => {
      await api.put('/v1/compliance/case-documents', { documents })
      return api.get<CaseChecks>(`/v1/compliance/cases${query}`)
    })
    if (saved) onChanged(saved)
  }

  return (
    <Box
      component="fieldset"
      aria-describedby={checks.chosen ? undefined : 'documents-note'}
      data-testid="document-choice"
      sx={{ border: 0, p: 0, m: 0 }}
    >
      <Typography component="legend" variant="body2">
        Every case should hold
      </Typography>
      <FormGroup row>
        {(Object.keys(DOCUMENTS) as DocumentType[]).map((kind) => (
          <FormControlLabel
            key={kind}
            control={
              <Checkbox
                size="small"
                checked={required.includes(kind)}
                disabled={busy}
                onChange={() => void toggle(kind)}
              />
            }
            label={DOCUMENTS[kind]}
          />
        ))}
      </FormGroup>
      {!checks.chosen && (
        <Typography id="documents-note" variant="body2" color="text.secondary">
          Nobody has chosen yet, so all four are looked for.
        </Typography>
      )}
      <ErrorLine message={error} />
    </Box>
  )
}
