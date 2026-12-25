import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../api/client'
import { useAction } from '../../api/useAction'
import { EmptyState } from '../../components/EmptyState'
import { ErrorLine, Field } from '../../components/Field'
import { SearchResults } from './SearchResults'
import type { SearchAnswer } from './types'

/** Finds the place in a document or a past case; it quotes and never writes an answer itself. */
export function SearchPanel() {
  const { busy, error, run } = useAction()
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState<SearchAnswer | null>(null)

  async function search(e: FormEvent) {
    e.preventDefault()
    const found = await run(() => api.post<SearchAnswer>('/v1/knowledge/search', { question }))
    setAnswer(found ?? null)
  }

  return (
    <section aria-label="Find a rule or a past resolution">
      <form role="search" onSubmit={(e) => void search(e)}>
        <Stack
          direction={{ xs: 'column', sm: 'row' }}
          spacing={2}
          sx={{ maxWidth: 720, alignItems: { sm: 'flex-start' } }}
        >
          <Field
            label="What are you looking for?"
            testId="knowledge-question"
            type="search"
            helperText="Use the words the document would use. DueFlow looks for words, not for meaning."
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <Button
            type="submit"
            variant="contained"
            disabled={busy || !question.trim()}
            data-testid="knowledge-search"
            sx={{ mt: { sm: '30px !important' }, flexShrink: 0 }}
          >
            {busy ? 'Searching…' : 'Search'}
          </Button>
        </Stack>
        <ErrorLine message={error} />
      </form>
      <div aria-live="polite">{answer && <SearchResults answer={answer} />}</div>
      {!answer && !error && (
        <EmptyState
          icon="search"
          title="Ask with the words of the document."
          hint="The answer is always a quotation: the page of an approved document, or how an earlier case was resolved."
        />
      )}
    </section>
  )
}
