import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../../App'
import { SessionProvider } from '../../api/session'
import type { Me } from '../../api/types'
// Loaded here, so that the first test does not spend its time on opening every page.
import '../../routes/appPages'
import '../../routes/pages'
import { errorResponse, jsonResponse, mockApi } from '../../test/mockApi'

afterEach(() => vi.unstubAllGlobals())

const HERE = { workspaceId: 'w1', name: 'First', role: 'owner', mayRestore: false }
const me: Me = {
  userId: 'u1',
  email: 'asha@a.test',
  name: null,
  signInMethods: ['password'],
  role: 'owner',
  workspaceId: 'w1',
  workspaceName: 'First',
  workspaces: [HERE],
  invitations: [],
  allowedActions: ['manage-workspace', 'manage-sources'],
  aiProcessingEnabled: false,
  csrfToken: 't',
}
const ERASED = '2027-01-01T06:00:00Z'
const deleted: Me = {
  ...me,
  erasedAt: ERASED,
  workspaces: [{ ...HERE, erasedAt: ERASED, mayRestore: true }],
}
const sheet = {
  sourceId: 's1',
  name: 'Store room',
  kind: 'stock',
  host: 'docs.google.com',
  lastReadAt: '2026-12-25T06:00:00Z',
  lastOutcome: 'imported',
  lastDetail: null,
  daily: false,
}
const none = { 'GET /v1/sources': () => jsonResponse({ sources: [] }) }
const fill = (testId: string, value: string) =>
  fireEvent.change(screen.getByTestId(testId), { target: { value } })
const body = (call?: { init: RequestInit }) => JSON.parse(String(call?.init.body))

async function open(path: string, routes: Parameters<typeof mockApi>[0], who: Me = me) {
  const api = mockApi({ ...none, 'GET /v1/me': () => jsonResponse(who), ...routes })
  render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <App />
      </SessionProvider>
    </MemoryRouter>,
  )
  await screen.findByRole('heading', { level: 1 }, { timeout: 10_000 })
  return api
}

describe('profile', () => {
  it('saves the name, and the sidebar says it', async () => {
    const { calls } = await open('/settings', {
      'PATCH /v1/me': () => jsonResponse({ ...me, name: 'Asha Rao' }),
    })
    expect(screen.getByTestId('profile-name-save')).toBeDisabled()
    fill('profile-name', ' Asha Rao ')
    await userEvent.click(screen.getByTestId('profile-name-save'))
    expect(await screen.findByText('Saved.')).toBeInTheDocument()
    expect(body(calls.at(-1))).toEqual({ name: 'Asha Rao' })
    expect(screen.getByRole('link', { name: 'Your profile' })).toHaveTextContent('Asha Rao')
  })

  it('changes the password, and keeps what was typed when it is refused', async () => {
    let answer = () => errorResponse(422, 'validation_failed', 'Your current password is wrong.')
    const { calls } = await open('/settings', { 'POST /v1/me/password': () => answer() })
    fill('password-current', 'old')
    fill('password-new', 'a much longer one')
    await userEvent.click(screen.getByTestId('password-save'))
    expect(await screen.findByRole('alert')).toHaveTextContent('Your current password is wrong.')
    expect(screen.getByTestId('password-new')).toHaveValue('a much longer one')
    answer = () => new Response(null, { status: 204 })
    await userEvent.click(screen.getByTestId('password-save'))
    expect(await screen.findByText(/Your password is changed/)).toBeInTheDocument()
    expect(body(calls.at(-1))).toEqual({ currentPassword: 'old', newPassword: 'a much longer one' }) // pragma: allowlist secret
    expect(screen.getByTestId('password-current')).toHaveValue('')
  })

  it('mails a link to someone who only uses Google', async () => {
    const { calls } = await open(
      '/settings',
      { 'POST /v1/auth/password-reset': () => new Response(null, { status: 204 }) },
      { ...me, signInMethods: ['google'] },
    )
    expect(screen.queryByTestId('password-current')).not.toBeInTheDocument()
    await userEvent.click(screen.getByTestId('password-mail'))
    expect(await screen.findByText(/A link is on its way to asha@a.test/)).toBeInTheDocument()
    expect(body(calls.at(-1))).toEqual({ email: 'asha@a.test' })
  })
})

describe('deleting a workspace', () => {
  it('asks for the name, then shows when it goes and how to restore it', async () => {
    const { calls } = await open('/settings?part=workspace', {
      'DELETE /v1/workspace': () => jsonResponse(deleted),
      'POST /v1/workspaces/restore': () => jsonResponse(me),
    })
    await userEvent.click(screen.getByTestId('workspace-delete'))
    const confirm = await screen.findByTestId('workspace-delete-confirm')
    fill('workspace-delete-name', 'first')
    expect(confirm).toBeDisabled()
    fill('workspace-delete-name', 'First')
    await userEvent.click(confirm)
    const row = await screen.findByTestId('workspace-closed')
    expect(row).toHaveTextContent('Erased for good on 1 January 2027.')
    expect(row).toHaveTextContent('Restore')
    expect(body(calls.at(-1))).toEqual({ confirmName: 'First' })
    await userEvent.click(row)
    await waitFor(() => expect(screen.queryByTestId('workspace-closed')).not.toBeInTheDocument())
    expect(calls.some((c) => c.path === '/v1/workspaces/restore')).toBe(true)
  })

  it('opens nothing else in a deleted workspace, and only an Owner can restore it', async () => {
    const { calls } = await open(
      '/cases',
      {},
      {
        ...deleted,
        workspaces: [{ ...HERE, role: 'accounts-executive', erasedAt: ERASED }],
      },
    )
    expect(await screen.findByTestId('workspace-closed')).toBeDisabled()
    expect(screen.queryByText('Restore')).not.toBeInTheDocument()
    expect(calls.some((c) => c.path.startsWith('/v1/cases'))).toBe(false)
  })

  it('is not offered to anyone but an Owner', async () => {
    await open('/settings?part=workspace', {}, { ...me, allowedActions: [] })
    expect(screen.getByText(/Only an Owner can rename or delete/)).toBeInTheDocument()
    expect(screen.queryByTestId('workspace-delete')).not.toBeInTheDocument()
    expect(screen.queryByTestId('source-add')).not.toBeInTheDocument()
  })
})

describe('data sources', () => {
  it('links a sheet and shows what was read', async () => {
    let answer = () => errorResponse(422, 'validation_failed', 'The link asks for a sign-in.')
    const { calls } = await open('/settings?part=sources', { 'POST /v1/sources': () => answer() })
    expect(await screen.findByTestId('no-sources')).toBeInTheDocument()
    await userEvent.click(screen.getByTestId('source-add'))
    await screen.findByTestId('source-name')
    fill('source-name', 'Store room')
    fill('source-url', 'https://docs.google.com/x')
    await userEvent.click(screen.getByTestId('source-save'))
    expect(await screen.findByText('The link asks for a sign-in.')).toBeInTheDocument()
    answer = () => jsonResponse({ sources: [sheet] }, 201)
    await userEvent.click(screen.getByTestId('source-save'))
    const row = await screen.findByTestId('source')
    expect(row).toHaveTextContent('Stock count from docs.google.com')
    expect(row).toHaveTextContent('New rows brought in')
    expect(body(calls.at(-1))).toEqual({
      name: 'Store room',
      kind: 'stock',
      url: 'https://docs.google.com/x',
    })
  })

  it('is read every morning only once an Owner turns that on', async () => {
    const { calls } = await open('/settings?part=sources', {
      'GET /v1/sources': () => jsonResponse({ sources: [sheet] }),
      'PUT /v1/sources/s1/daily': () => jsonResponse({ sources: [{ ...sheet, daily: true }] }),
    })
    const daily = await screen.findByRole('switch', { name: 'Read Store room every morning' })
    expect(daily).not.toBeChecked()
    await userEvent.click(daily)
    await waitFor(() => expect(daily).toBeChecked())
    expect(body(calls.at(-1))).toEqual({ daily: true })
  })

  it('reads one again, says why that failed, and removes it after asking', async () => {
    const failed = { ...sheet, lastOutcome: 'failed', lastDetail: 'The link took too long.' }
    await open('/settings?part=sources', {
      'GET /v1/sources': () => jsonResponse({ sources: [sheet] }),
      'POST /v1/sources/s1/read': () => jsonResponse({ sources: [failed] }),
      'DELETE /v1/sources/s1': () => jsonResponse({ sources: [] }),
    })
    await userEvent.click(await screen.findByTestId('source-read'))
    const status = await screen.findByText(/The link took too long/)
    expect(status).toHaveTextContent('The rows from before still count.')
    await userEvent.click(screen.getByRole('button', { name: 'Remove Store room' }))
    const asking = await screen.findByRole('dialog')
    await userEvent.click(within(asking).getByRole('button', { name: 'Remove link' }))
    expect(await screen.findByTestId('no-sources')).toBeInTheDocument()
  })
})
