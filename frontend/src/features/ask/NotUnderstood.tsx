import Box from '@mui/material/Box'
import Typography from '@mui/material/Typography'
import type { AskReply } from './types'

/** No answer is given to a question understood in part; it says which part. */
export function NotUnderstood({ missing }: { missing: NonNullable<AskReply['notUnderstood']> }) {
  const { words, which } = missing
  return (
    <Box data-testid="not-understood" sx={{ mt: 8, maxWidth: '75ch' }}>
      <Typography variant="h6" component="h2">
        {which.length > 0 ? 'Which one do you mean?' : 'I cannot answer that.'}
      </Typography>
      <Typography color="textSecondary" sx={{ mt: 1 }}>
        {which.length > 0 && `These names all fit: ${which.join(', ')}. Write more of the name.`}
        {which.length === 0 &&
          (words.length > 0
            ? `Not understood: ${words.join(', ')}. No answer is better than a guess.`
            : 'It could mean more than one thing, or nothing DueFlow keeps.')}
      </Typography>
    </Box>
  )
}
