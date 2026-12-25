import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import { PricedLinesForm } from './PricedLinesForm'
import type { LineDraft } from './types'

afterEach(() => vi.unstubAllGlobals())

const line = (over: Partial<LineDraft['lines'][number]>): LineDraft['lines'][number] => ({
  page: 1,
  text: '1  MS-10  MS rod  10  kg  62.00',
  item: 'MS-10',
  description: 'MS rod',
  unit: 'kg',
  quantity: '10',
  unitPrice: '62.00',
  taxRate: '18',
  check: null,
  ...over,
})
const DRAFT: LineDraft = {
  fileName: 'quote.pdf',
  pageCount: 2,
  scannedPages: [1],
  emptyPages: [2],
  goods: null,
  lines: [
    line({}),
    line({
      text: '2  8" bolt  as agreed  4',
      item: '8" bolt',
      quantity: '',
      check: 'The quantity could not be read.',
    }),
    line({ text: '3  Packing  1  50', item: 'Packing' }),
  ],
  notRead: [{ page: 1, text: 'Free samples' }],
}
const DRAFTS = 'POST /v1/procurement/line-drafts'
const onSaved = vi.fn()

function form() {
  render(
    <PricedLinesForm
      label="Add"
      path="/v1/quotes"
      testId="quote"
      fileLabel="File"
      saveLabel="Add quotation"
      onSaved={onSaved}
      onCancel={() => undefined}
    >
      <span />
    </PricedLinesForm>,
  )
}
const choose = (name: string, type: string) =>
  fireEvent.change(screen.getByTestId('quote-file'), {
    target: { files: [new File(['x'], name, { type })] },
  })
const textOf = (file: File) =>
  new Promise((done) => {
    const reader = new FileReader()
    reader.onload = () => done(reader.result)
    reader.readAsText(file)
  })

it('shows what was read beside its source and sends what the person checked', async () => {
  const { calls } = mockApi({
    [DRAFTS]: () => jsonResponse(DRAFT),
    'POST /v1/quotes': () => jsonResponse({ ok: true }, 201),
  })
  form()
  choose('quote.pdf', 'application/pdf')
  expect(screen.getByTestId('quote-save')).toBeDisabled()
  expect(await screen.findAllByTestId('draft-line')).toHaveLength(3)
  expect(screen.getByText('The quantity could not be read.')).toBeInTheDocument()
  expect(screen.getByText(/This is a scan/)).toBeInTheDocument()
  expect(screen.getByText('No lines were found on page 2.')).toBeInTheDocument()
  expect(screen.getByTestId('draft-not-read')).toHaveTextContent('Free samples')
  expect(screen.queryByText(/As read, they come to/)).not.toBeInTheDocument()

  fireEvent.change(screen.getAllByTestId('draft-quantity')[1], { target: { value: '5' } })
  fireEvent.click(screen.getByRole('button', { name: 'Leave out row 4' }))
  expect(screen.getByTestId('quote-save')).toHaveTextContent('Lines checked: add quotation')
  fireEvent.submit(screen.getByTestId('quote-form'))
  await waitFor(() => expect(onSaved).toHaveBeenCalledWith({ ok: true }))
  const sent = (calls.at(-1)?.init.body as FormData).get('file') as File
  expect(sent.name).toBe('quote.pdf')
  expect(await textOf(sent)).toBe(
    'item,description,quantity,unit,unit price,gst\n' +
      '"MS-10","MS rod","10","kg","62.00","18"\n' +
      '"8"" bolt","MS rod","5","kg","62.00","18"',
  )
})

it('says why a PDF cannot be read, and a CSV needs no reading', async () => {
  const { calls } = mockApi({
    [DRAFTS]: () => errorResponse(422, 'validation_failed', 'No table of lines was found.'),
  })
  form()
  choose('letter.pdf', '')
  expect(await screen.findByText('No table of lines was found.')).toBeInTheDocument()
  expect(screen.getByTestId('quote-save')).toBeDisabled()
  choose('lines.csv', 'text/csv')
  await waitFor(() => expect(screen.getByTestId('quote-save')).toBeEnabled())
  expect(screen.queryByText('No table of lines was found.')).not.toBeInTheDocument()
  expect(calls).toHaveLength(1)
})
