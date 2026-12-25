import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SessionProvider } from '../../api/session'
import { standingLabel } from '../../components/recordWords'
import RecordsPage from '../../pages/RecordsPage'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'
import type { CaseChecks, RecordCopy, RecordList, RequiredRecord } from './types'
import { validity } from './words'

afterEach(() => vi.unstubAllGlobals())

const ME = { userId: 'u1', email: 'o@a.test', role: 'owner', workspaceId: 'w1', csrfToken: 'c' }
const COPY: RecordCopy = {
  copyId: 'c1',
  fileName: 'licence.pdf',
  number: 'FL-12',
  validFrom: null,
  expiresOn: '2026-02-10',
  noExpiry: false,
  addedAt: '2026-01-01T00:00:00Z',
}
const LICENCE: RequiredRecord = {
  requiredId: 'r1',
  name: 'Factory licence',
  vendorName: null,
  remindDays: 30,
  status: 'expiring',
  on: '2026-02-10',
  days: 20,
  copies: [COPY],
}
const REPORT: RequiredRecord = {
  ...LICENCE,
  requiredId: 'r2',
  name: 'Test report',
  vendorName: 'Steelco',
  remindDays: 1,
  status: 'missing',
  on: null,
  days: null,
  copies: [],
}
const LIST: RecordList = { today: '2026-01-21', records: [REPORT, LICENCE] }
const CHECKS: CaseChecks = {
  requiredDocuments: ['po', 'invoice', 'delivery-evidence', 'buyer-receipt'],
  chosen: false,
  periodFrom: null,
  periodTo: null,
  caseCount: 3,
  undatedCount: 1,
  cases: [
    {
      caseId: 'k1',
      caseNumber: 'C-0001',
      buyerName: 'Zenith',
      invoiceNumber: 'INV-1',
      invoiceDate: '2026-01-05',
      openExceptions: 1,
      unread: [],
      findings: [
        {
          kind: 'missing-document',
          text: 'No invoice in the case',
          otherCaseId: null,
          unconfirmed: false,
        },
        {
          kind: 'invoice-number-reused',
          text: 'Invoice number INV-1 is also on case C-0002',
          otherCaseId: 'k2',
          unconfirmed: true,
        },
      ],
    },
    {
      caseId: 'k3',
      caseNumber: 'C-0003',
      buyerName: 'Orbit',
      invoiceNumber: null,
      invoiceDate: null,
      openExceptions: 0,
      unread: ['date of the invoice'],
      findings: [],
    },
  ],
}

function open(routes: Parameters<typeof mockApi>[0] = {}) {
  const { calls } = mockApi({
    'GET /v1/me': () => jsonResponse(ME),
    'GET /v1/compliance/records': () => jsonResponse(LIST),
    'GET /v1/compliance/cases': () => jsonResponse(CHECKS),
    ...routes,
  })
  render(
    <MemoryRouter>
      <SessionProvider>
        <RecordsPage />
      </SessionProvider>
    </MemoryRouter>,
  )
  return calls
}

describe('records page', () => {
  it('says which records need work, and why', async () => {
    open()
    const [report, licence] = await screen.findAllByTestId('record-item')
    expect(screen.getByTestId('records-summary')).toHaveTextContent('2 records, 2 to look at.')
    expect(report).toHaveTextContent('Test reportSteelcoNo copy')
    expect(report).toHaveTextContent('1 day before it ends')
    expect(licence).toHaveTextContent('Factory licenceYour companyEnds in 20 days')
    expect(within(licence).getByRole('link', { name: 'licence.pdf' })).toHaveAttribute(
      'href',
      '/v1/compliance/copies/c1/file',
    )
    fireEvent.click(within(licence).getByTestId('record-open'))
    const detail = screen.getByRole('dialog', { name: 'Factory licence' })
    expect(detail).toHaveTextContent('Reminder 30 days before it ends')
    expect(within(detail).getByTestId('record-copy')).toHaveTextContent(
      'licence.pdf, number FL-12, valid until 2026-02-10',
    )
  })

  it('adds a record and keeps what was typed when it is refused', async () => {
    let refuse = true
    open({
      'POST /v1/compliance/records': () =>
        refuse
          ? errorResponse(409, 'conflict', 'This record is already in the list.')
          : jsonResponse({ ...LIST, records: [REPORT] }, 201),
    })
    fireEvent.click(await screen.findByTestId('record-add'))
    fireEvent.change(screen.getByTestId('record-name'), { target: { value: 'Test report' } })
    fireEvent.click(screen.getByTestId('record-save'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent('already in the list')
    expect(screen.getByTestId('record-name')).toHaveValue('Test report')
    refuse = false
    fireEvent.click(screen.getByTestId('record-save'))
    expect(await screen.findByTestId('record-add')).toBeInTheDocument()
    expect(screen.getAllByTestId('record-item')).toHaveLength(1)
  })

  it('says that a removed copy cannot be brought back before it deletes it', async () => {
    const calls = open({
      'DELETE /v1/compliance/copies/c1': () =>
        jsonResponse({ ...LIST, records: [{ ...LICENCE, status: 'missing', copies: [] }] }),
    })
    const licence = (await screen.findAllByTestId('record-item'))[1]
    fireEvent.click(within(licence).getByTestId('record-open'))
    fireEvent.click(screen.getByTestId('copy-remove'))
    const dialog = await screen.findByRole('dialog')
    expect(dialog).toHaveTextContent('licence.pdf will be deleted and cannot be brought back.')
    expect(calls.some((c) => c.method === 'DELETE')).toBe(false)
    fireEvent.click(within(dialog).getByRole('button', { name: 'Remove copy' }))
    await waitFor(() => expect(screen.queryByText('licence.pdf')).toBeNull())
    expect(screen.getByTestId('record-item')).toHaveTextContent('No copy')
  })

  it('lists what is wrong in each case and marks what nobody confirmed', async () => {
    open()
    const [first, second] = await screen.findAllByTestId('case-check')
    expect(screen.getByTestId('case-checks-summary')).toHaveTextContent(
      '3 cases, 1 with something to look at. 1 without a known invoice date',
    )
    expect(first).toHaveTextContent('INV-12026-01-05Invoice')
    expect(first).toHaveTextContent('also on case C-0002 (read by AI, not confirmed)')
    expect(first).toHaveTextContent('1 open exception from the invoice checks')
    expect(second).toHaveTextContent('Not read, so not compared: date of the invoice')
    expect(second).toHaveTextContent('date not known')
    expect(second).toHaveTextContent('Nothing missing')
  })

  it('uses the chosen period for the list and for the pack', async () => {
    const calls = open()
    await screen.findAllByTestId('case-check')
    expect(screen.getByTestId('pack-download')).toHaveAttribute('href', '/v1/compliance/pack')
    fireEvent.change(screen.getByTestId('period-from'), { target: { value: '2026-01-01' } })
    fireEvent.click(screen.getByTestId('period-show'))
    await screen.findAllByTestId('case-check')
    expect(screen.getByTestId('pack-download')).toHaveAttribute(
      'href',
      '/v1/compliance/pack?from=2026-01-01',
    )
    expect(calls.at(-1)?.path).toContain('?from=2026-01-01')
  })

  it('lets a person choose which documents a case needs', async () => {
    let chosen = false
    const calls = open({
      'PUT /v1/compliance/case-documents': () => {
        chosen = true
        return new Response(null, { status: 204 })
      },
      'GET /v1/compliance/cases': () =>
        jsonResponse(
          chosen ? { ...CHECKS, chosen, requiredDocuments: ['po', 'invoice'], cases: [] } : CHECKS,
        ),
    })
    expect(await screen.findByText(/Nobody has chosen yet/)).toBeInTheDocument()
    fireEvent.click(screen.getByTestId('tab-case-documents'))
    fireEvent.click(screen.getByRole('checkbox', { name: 'Delivery proof' }))
    expect(await screen.findByText(/3 cases, 0 with/)).toBeInTheDocument()
    expect(JSON.parse(String(calls.find((c) => c.method === 'PUT')?.init.body))).toEqual({
      documents: ['po', 'invoice', 'buyer-receipt'],
    })
    expect(screen.queryByText(/Nobody has chosen yet/)).toBeNull()
  })

  it('names every standing and validity in plain words', () => {
    const label = (change: Partial<RequiredRecord>) =>
      standingLabel({ ...LICENCE, ...change }).label
    expect(label({ status: 'expired', days: -1 })).toBe('Expired yesterday')
    expect(label({ status: 'expired', days: -9 })).toBe('Expired 9 days ago')
    expect(label({ status: 'expiring', days: 0 })).toBe('Ends today')
    expect(label({ status: 'expiring', days: 1 })).toBe('Ends tomorrow')
    expect(label({ status: 'not-started' })).toBe('Valid only from 2026-02-10')
    expect(label({ status: 'unknown' })).toBe('End date not recorded')
    expect(label({ status: 'valid' })).toBe('Valid until 2026-02-10')
    expect(label({ status: 'valid', on: null })).toBe('Valid, no end date')
    expect(validity({ ...COPY, noExpiry: true, expiresOn: null })).toBe('valid without an end')
    expect(validity({ ...COPY, validFrom: '2026-01-01' })).toContain('from 2026-01-01 until')
    expect(validity({ ...COPY, expiresOn: null })).toBe('end date not recorded')
  })
})
