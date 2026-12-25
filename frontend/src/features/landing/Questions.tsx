import Accordion from '@mui/material/Accordion'
import AccordionDetails from '@mui/material/AccordionDetails'
import AccordionSummary from '@mui/material/AccordionSummary'
import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import { Icon } from '../../components/Icon'
import { HEADING, PAGE } from './layout'

const QUESTIONS = [
  [
    'Do we have to change how we work?',
    'No. You add the papers you already have, as PDFs or photos. Stock, work lists and bank statements come in as CSV files from your spreadsheet or accounts software.',
  ],
  [
    'What if it reads a number wrongly?',
    'Nothing it reads counts until a person confirms it. Each value shows the words and the page it came from, and what cannot be read reliably is left for you to enter.',
  ],
  [
    'Will it write to our customers by itself?',
    'Never. It drafts a message; the Owner reads it, changes it and approves it. Without that approval nothing goes out.',
  ],
  [
    'Do we have to use AI?',
    'No. It is off until the Owner turns it on. You can type every value instead, and the checks are fixed rules, not AI. If you turn it on, the text of your documents is sent to a hosted AI provider (Google Gemini or Anthropic) to read values from it.',
  ],
  [
    'Who can see our papers?',
    'Only the people you invite, each with a role you choose. Uploaded files are stored encrypted, and a log keeps who confirmed, approved or sent each thing.',
  ],
  [
    'Does the whole team have to start at once?',
    'No. Begin on your own with the one invoice that is stuck today, and invite people when it helps.',
  ],
]

/** What a careful owner asks before trying it. */
export function Questions() {
  return (
    <Box
      component="section"
      id="questions"
      aria-labelledby="questions-heading"
      sx={{
        ...PAGE,
        py: { xs: 18, md: 26 },
        scrollMarginTop: 56,
        display: 'grid',
        gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'minmax(0, 4fr) minmax(0, 7fr)' },
        columnGap: 24,
        rowGap: 10,
      }}
    >
      <Typography id="questions-heading" variant="h4" component="h2" sx={HEADING}>
        What owners ask first
      </Typography>
      <div>
        {QUESTIONS.map(([question, answer], i) => (
          <Accordion
            key={question}
            disableGutters
            square
            elevation={0}
            defaultExpanded={i === 0}
            sx={{ borderBottom: 1, borderColor: 'divider', '&::before': { display: 'none' } }}
          >
            <AccordionSummary
              id={`question-${i}`}
              aria-controls={`answer-${i}`}
              expandIcon={<Icon name="down" sx={{ fontSize: 20 }} />}
              sx={{ px: 0, py: 2 }}
            >
              <Typography component="span" sx={{ fontSize: '1.0625rem', fontWeight: 600 }}>
                {question}
              </Typography>
            </AccordionSummary>
            <AccordionDetails sx={{ px: 0, pt: 0, pb: 6 }}>
              <Typography color="textSecondary" sx={{ maxWidth: '68ch' }}>
                {answer}
              </Typography>
            </AccordionDetails>
          </Accordion>
        ))}
      </div>
    </Box>
  )
}
