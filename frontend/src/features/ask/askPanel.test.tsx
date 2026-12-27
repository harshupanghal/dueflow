import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SessionProvider } from '../../api/session'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import { AskPanel } from './AskPanel'
import type { AnswerRow, AskReply } from './types'

afterEach(() => vi.unstubAllGlobals())

const EXAMPLES = ['Who owes us the most?', 'Which orders are late?']
const ROW: AnswerRow = {
  type: 'case',
  id: 'k1',
  label: 'INV-1',
  who: 'Zenith',
  value: '120000.00',
  unit: null,
  note: '95 days old',
  reasons: [],
  standing: null,
}

function reply(rows: AnswerRow[], total = rows.length): AskReply {
  return {
    today: '2026-12-27',
    answer: {
      kind: 'owed',
      sentence: 'Zenith owes 1,20,000.00.',
      notes: ['1 case without a confirmed invoice total not counted.'],
      rows,
      total,
      page: '/payments',
    },
    notUnderstood: null,
    examples: EXAMPLES,
  }
}

function open(answer: () => Response) {
  const api = mockApi({
    'GET /v1/ask/examples': () => jsonResponse({ examples: EXAMPLES }),
    'POST /v1/ask': answer,
  })
  render(
    <MemoryRouter>
      <SessionProvider>
        <AskPanel />
      </SessionProvider>
    </MemoryRouter>,
  )
  return api
}

const ask = async (text: string) => {
  await userEvent.type(screen.getByTestId('ask-question'), text)
  await userEvent.click(screen.getByTestId('ask'))
}

describe('asking a question', () => {
  it('answers with the records behind the figure and what is not in it', async () => {
    const api = open(() => jsonResponse(reply([ROW], 30)))
    await ask('How much does Zenith owe?')
    expect(await screen.findByText('Zenith owes 1,20,000.00.')).toBeVisible()
    expect(screen.getByText(/without a confirmed invoice total/)).toBeVisible()
    const row = screen.getByTestId('answer-row')
    expect(row).toHaveTextContent('95 days old')
    expect(row).toHaveTextContent('1,20,000.00')
    expect(screen.getByRole('link', { name: 'INV-1' })).toHaveAttribute('href', '/cases/k1')
    expect(screen.getByText(/The first 1 of 30/)).toBeVisible()
    const sent = api.calls.find((c) => c.method === 'POST')!
    expect(JSON.parse(sent.init.body as string)).toEqual({ question: 'How much does Zenith owe?' })
  })

  it('writes order reasons and record dates in words', async () => {
    const plain = { ...ROW, value: null, note: null }
    open(() =>
      jsonResponse(
        reply([
          {
            ...plain,
            type: 'order',
            id: 's1',
            reasons: [{ kind: 'dispatch-overdue', subject: null, days: 3, quantity: null }],
          },
          { ...plain, type: 'record', standing: { status: 'expired', on: '2026-12-26', days: -1 } },
          { ...plain, type: 'stock', value: '40', unit: 'kg' },
        ]),
      ),
    )
    await ask('Which orders are late?')
    const [order, record, stock] = await screen.findAllByTestId('answer-row')
    expect(order).toHaveTextContent('Not fully dispatched, 3 days past the promised date')
    expect(record).toHaveTextContent('Expired yesterday')
    expect(stock).toHaveTextContent('40 kg')
  })

  it('names the words it does not know, and asks an offered question on a click', async () => {
    let answer: AskReply = {
      ...reply([]),
      answer: null,
      notUnderstood: { words: ['weather'], which: [] },
    }
    open(() => jsonResponse(answer))
    await ask('weather')
    expect(await screen.findByTestId('not-understood')).toHaveTextContent('Not understood: weather')
    answer = reply([ROW])
    await userEvent.click(screen.getByRole('button', { name: 'Who owes us the most?' }))
    expect(await screen.findByTestId('answer')).toBeVisible()
    expect(screen.getByTestId('ask-question')).toHaveValue('Who owes us the most?')
    expect(screen.queryByTestId('not-understood')).toBeNull()
  })

  it('asks which name is meant, and shows a failure', async () => {
    let failing = false
    open(() =>
      failing
        ? errorResponse(500, 'internal', 'Something went wrong.')
        : jsonResponse({
            ...reply([]),
            answer: null,
            notUnderstood: { words: [], which: ['Zenith Motors', 'Zenith Tools'] },
          }),
    )
    await ask('Zenith')
    expect(await screen.findByText('Which one do you mean?')).toBeVisible()
    expect(screen.getByText(/Zenith Motors, Zenith Tools/)).toBeVisible()
    failing = true
    await userEvent.click(screen.getByTestId('ask'))
    expect(await screen.findByRole('alert')).toBeVisible()
    expect(screen.queryByTestId('not-understood')).toBeNull()
  })
})
