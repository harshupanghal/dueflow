import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Typography from '@mui/material/Typography'

interface Props {
  title: string
  questions: string[]
  disabled: boolean
  onAsk: (question: string) => void
}

/** Every question that can be asked, with names from the workspace's own records. */
export function ExampleQuestions({ title, questions, disabled, onAsk }: Props) {
  if (questions.length === 0) return null
  return (
    <Box component="section" aria-label={title} sx={{ mt: 10 }}>
      <Typography variant="subtitle1" component="h2" sx={{ mb: 1 }}>
        {title}
      </Typography>
      <Box
        component="ul"
        sx={{ m: 0, ml: -2.5, p: 0, listStyle: 'none', columns: { sm: 2 }, maxWidth: 820 }}
      >
        {questions.map((q) => (
          <Box component="li" key={q} sx={{ breakInside: 'avoid' }}>
            <Button
              size="small"
              disabled={disabled}
              onClick={() => onAsk(q)}
              sx={{ fontWeight: 400, textAlign: 'left' }}
            >
              {q}
            </Button>
          </Box>
        ))}
      </Box>
    </Box>
  )
}
