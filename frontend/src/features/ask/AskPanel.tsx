import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { useResource } from '../../api/useResource'
import { ErrorLine, Field } from '../../components/Field'
import { AnswerView } from './AnswerView'
import { ExampleQuestions } from './ExampleQuestions'
import { NotUnderstood } from './NotUnderstood'
import type { AskReply, Examples } from './types'

/** The longest question the backend reads. */
const MOST = 200

/** Plain words in, figures and the records behind them out. Fixed rules, so it says when it does
 *  not know instead of guessing. */
export function AskPanel() {
  const { busy, error, run } = useAction()
  const [question, setQuestion] = useState('')
  const [reply, setReply] = useState<AskReply | null>(null)
  const { data: start } = useResource(() => api.get<Examples>('/v1/ask/examples'), [])

  async function ask(text: string) {
    setQuestion(text)
    setReply((await run(() => api.post<AskReply>('/v1/ask', { question: text }))) ?? null)
  }

  return (
    <section aria-label="Ask a question">
      <form
        role="search"
        onSubmit={(e: FormEvent) => {
          e.preventDefault()
          void ask(question.trim())
        }}
      >
        <Stack
          direction={{ xs: 'column', sm: 'row' }}
          spacing={2}
          sx={{ maxWidth: 720, alignItems: { sm: 'flex-start' } }}
        >
          <Field
            label="What do you want to know?"
            testId="ask-question"
            type="search"
            helperText="Answered from your own records by fixed rules, without AI."
            value={question}
            onChange={(e) => setQuestion(e.target.value.slice(0, MOST))}
          />
          <Button
            type="submit"
            variant="contained"
            disabled={busy || !question.trim()}
            data-testid="ask"
            sx={{ mt: { sm: '38px !important' }, flexShrink: 0 }}
          >
            {busy ? 'Looking…' : 'Ask'}
          </Button>
        </Stack>
        <ErrorLine message={error} />
      </form>
      <div aria-live="polite">
        {reply?.answer && <AnswerView answer={reply.answer} />}
        {reply?.notUnderstood && <NotUnderstood missing={reply.notUnderstood} />}
      </div>
      <ExampleQuestions
        title={reply?.notUnderstood ? 'Try one of these' : 'You can ask'}
        questions={reply?.examples ?? start?.examples ?? []}
        disabled={busy}
        onAsk={(text) => void ask(text)}
      />
    </section>
  )
}
