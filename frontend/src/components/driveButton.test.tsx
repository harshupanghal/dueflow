import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { Field } from './Field'

/** What Google's two scripts put on the page, answering at once. */
function google(over: { docs?: object[]; token?: string; refusal?: string } = {}) {
  const seen: Record<string, unknown> = {}
  const builder = {
    addView: () => builder,
    setOAuthToken: (token: string) => ((seen.token = token), builder),
    setDeveloperKey: (key: string) => ((seen.key = key), builder),
    setAppId: (id: string) => ((seen.appId = id), builder),
    setCallback: (done: (a: object) => void) => ((seen.done = done), builder),
    build: () => ({
      setVisible: () =>
        (seen.done as (a: object) => void)(
          over.docs ? { action: 'picked', docs: over.docs } : { action: 'cancel' },
        ),
    }),
  }
  vi.stubGlobal('google', {
    picker: {
      PickerBuilder: function () {
        return builder
      },
      DocsView: function () {
        return { setIncludeFolders: () => ({}) }
      },
    },
    accounts: {
      oauth2: {
        initTokenClient: (o: {
          scope: string
          callback: (r: object) => void
          error_callback: (e: object) => void
        }) => ({
          requestAccessToken: () => {
            seen.scope = o.scope
            if (over.refusal) o.error_callback({ type: over.refusal })
            else o.callback({ access_token: 'only-for-this' })
          },
        }),
      },
    },
  })
  return seen
}

/** jsdom has no DataTransfer, and its file inputs take a FileList only. */
function takesFiles(input: HTMLElement) {
  let files: File[] = []
  Object.defineProperty(input, 'files', {
    configurable: true,
    get: () => files,
    set: (now: File[]) => (files = now),
  })
}

beforeEach(() => {
  vi.stubEnv('VITE_GOOGLE_CLIENT_ID', '1234-abc.apps.googleusercontent.com')
  vi.stubEnv('VITE_GOOGLE_API_KEY', 'test-key')
  vi.stubGlobal(
    'DataTransfer',
    class {
      files: File[] = []
      items = { add: (file: File) => this.files.push(file) }
    },
  )
})
afterEach(() => {
  vi.unstubAllEnvs()
  vi.unstubAllGlobals()
})

function choose(onChange = vi.fn()) {
  render(
    <Field
      label="Order"
      testId="order-file"
      type="file"
      helperText="A PDF"
      onChange={(e) => onChange((e.target as HTMLInputElement).files?.[0])}
    />,
  )
  takesFiles(screen.getByTestId('order-file'))
  fireEvent.click(screen.getByRole('button', { name: 'Choose from Google Drive' }))
  return onChange
}
const answers = (body: string, status = 200) => {
  const fetched = vi.fn(async () => new Response(body, { status }))
  vi.stubGlobal('fetch', fetched)
  return fetched
}

it('puts the chosen file into the field, asking for access to chosen files only', async () => {
  const seen = google({ docs: [{ id: 'f/1', name: 'PO 7.pdf', mimeType: 'application/pdf' }] })
  const fetched = answers('%PDF')
  const onChange = choose()
  await waitFor(() => expect(onChange).toHaveBeenCalledOnce())
  const file = onChange.mock.calls[0][0] as File
  expect([file.name, file.type]).toEqual(['PO 7.pdf', 'application/pdf'])
  expect(seen.scope).toBe('https://www.googleapis.com/auth/drive.file')
  expect([seen.token, seen.key, seen.appId]).toEqual(['only-for-this', 'test-key', '1234'])
  expect(fetched).toHaveBeenCalledWith(
    'https://www.googleapis.com/drive/v3/files/f%2F1?alt=media',
    { headers: { Authorization: 'Bearer only-for-this' }, credentials: 'omit' },
  )
})

it('takes a Google Sheet as a CSV', async () => {
  google({
    docs: [{ id: 's1', name: 'Stock', mimeType: 'application/vnd.google-apps.spreadsheet' }],
  })
  const fetched = answers('item,quantity')
  const onChange = choose()
  await waitFor(() => expect(onChange).toHaveBeenCalledOnce())
  expect((onChange.mock.calls[0][0] as File).name).toBe('Stock.csv')
  expect(fetched).toHaveBeenCalledWith(
    expect.stringContaining('/s1/export?mimeType=text%2Fcsv'),
    expect.anything(),
  )
})

it.each([
  [{ docs: [{ id: 'a', name: 'a', mimeType: 'video/mp4', sizeBytes: '99000000' }] }, '10 MB'],
  [
    { docs: [{ id: 'a', name: 'a', mimeType: 'application/vnd.google-apps.form' }] },
    'cannot be used here',
  ],
  [{ refusal: 'popup_failed_to_open' }, 'blocked the window'],
])('says in the field why a file cannot be taken: %#', async (over, why) => {
  google(over)
  const fetched = answers('')
  const onChange = choose()
  expect(await screen.findByText(new RegExp(why))).toBeInTheDocument()
  expect(onChange).not.toHaveBeenCalled()
  expect(fetched).not.toHaveBeenCalled()
})

it('says when Google does not hand the file over', async () => {
  google({ docs: [{ id: 'a', name: 'a.pdf', mimeType: 'application/pdf' }] })
  answers('no', 403)
  choose()
  expect(await screen.findByText(/did not hand over that file/)).toBeInTheDocument()
})

it.each([{}, { refusal: 'popup_closed' }])(
  'leaves the field alone when nothing is chosen',
  async (over) => {
    google(over)
    const onChange = choose()
    const button = screen.getByRole('button', { name: 'Choose from Google Drive' })
    await waitFor(() => expect(button).toBeEnabled())
    expect(onChange).not.toHaveBeenCalled()
    expect(screen.getByText('A PDF')).toBeInTheDocument()
  },
)

it('is not offered without the key, or on other fields', () => {
  render(<Field label="Name" testId="name" />)
  vi.stubEnv('VITE_GOOGLE_API_KEY', '')
  render(<Field label="Order" testId="order-file" type="file" />)
  expect(screen.queryByRole('button')).not.toBeInTheDocument()
})
