import Alert from '@mui/material/Alert'
import FormControlLabel from '@mui/material/FormControlLabel'
import Switch from '@mui/material/Switch'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { ErrorLine } from '../../components/Field'

/** The version of the notice shown below; change it whenever the wording changes. */
const NOTICE_VERSION = 'v2'

/** The backend lets only the Owner change this and answers anyone else with a refusal. Turning AI processing on records the consent (FR5.1). */
export function AiProcessingSwitch({ initiallyOn }: { initiallyOn: boolean }) {
  const [on, setOn] = useState(initiallyOn)
  const { busy, error, run } = useAction()

  async function toggle(enabled: boolean) {
    const saved = await run(() =>
      api.put<{ enabled: boolean }>('/v1/workspace/ai-processing', {
        enabled,
        consentNoticeVersion: NOTICE_VERSION,
      }),
    )
    if (saved) setOn(saved.enabled)
  }

  return (
    <Alert
      severity={on ? 'success' : 'info'}
      data-testid="ai-processing"
      sx={{ alignItems: 'flex-start' }}
    >
      <FormControlLabel
        label="AI processing"
        control={
          <Switch
            checked={on}
            disabled={busy}
            onChange={(e) => void toggle(e.target.checked)}
            slotProps={{ input: { 'data-testid': 'ai-processing-switch' } as object }}
          />
        }
      />
      <Typography variant="body2">
        When this is on, the text of uploaded documents is sent to a hosted AI provider (Google
        Gemini or Anthropic, as this installation is set up) to read values from them.
      </Typography>
      <ErrorLine message={error} />
    </Alert>
  )
}
