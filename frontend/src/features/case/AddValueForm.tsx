import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine, Field } from '../../components/Field'
import { FIELD_CHOICES, isDateField } from './fieldChoices'
import { documentLabel, labelFor } from './labels'

interface Props {
  caseId: string
  /** Keys that already have a row: those are edited there. */
  existing: Set<string>
  onDone: () => void
}

/** Types in a value that was not read from a document, for when reading is off or failed. */
export function AddValueForm({ caseId, existing, onDone }: Props) {
  const [role, setRole] = useState('po')
  const [choice, setChoice] = useState('line:quantity')
  const [line, setLine] = useState('L1')
  const [value, setValue] = useState('')
  const [open, setOpen] = useState(false)
  const { busy, error, run } = useAction()
  const [scope, name] = choice.split(':')
  const key = scope === 'line' ? `${role}.line.${line.trim()}.${name}` : `${role}.${name}`
  const lineMissing = scope === 'line' && !/^[^./]{1,40}$/.test(line.trim())
  const taken = existing.has(key)

  async function add() {
    const saved = await run(() =>
      api.put(`/v1/cases/${caseId}/values/${encodeURIComponent(key)}`, {
        action: 'enter',
        value: value.trim(),
        valueVersion: 0,
      }),
    )
    if (saved) {
      setValue('')
      onDone()
    }
  }

  const options = FIELD_CHOICES[role]
  if (!open)
    return (
      <Button data-testid="add-value-open" sx={{ mt: 6, ml: -4 }} onClick={() => setOpen(true)}>
        Enter a value by hand
      </Button>
    )
  return (
    <Box
      component="section"
      aria-label="Enter a value by hand"
      data-testid="add-value-form"
      sx={{ mt: 10 }}
    >
      <Typography variant="subtitle1" component="h3">
        Enter a value by hand
      </Typography>
      <Typography variant="body2" color="textSecondary">
        A value typed in has no source in a document, so it cannot be quoted in a message to the
        buyer.
      </Typography>
      <Stack
        direction="row"
        spacing={3}
        useFlexGap
        sx={{ flexWrap: 'wrap', alignItems: 'flex-end' }}
      >
        <Field
          select
          label="Document"
          testId="add-value-role"
          value={role}
          sx={{ width: 160 }}
          onChange={(e) => {
            setRole(e.target.value)
            setChoice(`line:${FIELD_CHOICES[e.target.value].line[0]}`)
          }}
        >
          {Object.keys(FIELD_CHOICES).map((r) => (
            <option key={r} value={r}>
              {documentLabel(r)}
            </option>
          ))}
        </Field>
        <Field
          select
          label="Field"
          testId="add-value-field"
          value={choice}
          sx={{ width: 220 }}
          onChange={(e) => setChoice(e.target.value)}
        >
          {(['line', 'header'] as const).flatMap((s) =>
            options[s].map((n) => (
              <option key={`${s}:${n}`} value={`${s}:${n}`}>
                {`${s === 'line' ? 'Line: ' : ''}${labelFor(`${role}.${n}`).slice(documentLabel(role).length + 1)}`}
              </option>
            )),
          )}
        </Field>
        {scope === 'line' && (
          <Field
            label="Line"
            testId="add-value-line"
            value={line}
            sx={{ width: 90 }}
            onChange={(e) => setLine(e.target.value)}
          />
        )}
        <Field
          label={isDateField(name) ? 'Value (YYYY-MM-DD)' : 'Value'}
          testId="add-value-text"
          value={value}
          sx={{ width: 200 }}
          onChange={(e) => setValue(e.target.value)}
        />
        <Button
          variant="outlined"
          data-testid="add-value-save"
          disabled={busy || value.trim() === '' || lineMissing || taken}
          onClick={() => void add()}
        >
          Add value
        </Button>
      </Stack>
      {taken && <Typography variant="body2">That value is already in the list above.</Typography>}
      <ErrorLine message={error} />
    </Box>
  )
}
