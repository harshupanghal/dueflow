import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'

const STEPS = [
  'The draft is written from the check results, quoting the documents.',
  'You can edit it, then ask for approval.',
  'The workspace Owner reviews the recipient and the text.',
  'It is sent only after that approval, and only once.',
]

/** How a message gets out, so nobody wonders whether saving will send it. */
export function MessageRules() {
  return (
    <Box sx={{ p: 5, borderRadius: 3, bgcolor: 'background.default' }}>
      <Typography variant="subtitle1" component="h3">
        Nothing is sent on its own
      </Typography>
      <Box component="ol" sx={{ pl: 5, mb: 0, '& li': { mb: 2, typography: 'body2' } }}>
        {STEPS.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </Box>
    </Box>
  )
}
