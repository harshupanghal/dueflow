import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { firstPage } from '../api/firstPage'
import { SessionProvider } from '../api/session'
import type { Me } from '../api/types'
import { AppShell } from '../components/AppShell'
import { errorResponse, jsonResponse, mockApi } from '../test/mockApi'
import JoinPage from './JoinPage'
import LoginPage from './LoginPage'
import WorkspacesPage from './WorkspacesPage'

afterEach(() => vi.unstubAllGlobals())

const FIRST = { workspaceId: 'w1', name: 'First', role: 'owner', mayRestore: false }
const SECOND = { workspaceId: 'w2', name: 'Second', role: 'accounts-executive', mayRestore: false }
const INVITATION = { inviteId: 'i3', workspaceName: 'Third', role: 'accounts-executive' }
const me: Me = {
  userId: 'u1',
  email: 'asha@a.test',
  role: 'owner',
  workspaceId: 'w1',
  workspaceName: 'First',
  workspaces: [FIRST, SECOND],
  invitations: [],
  aiProcessingEnabled: false,
  csrfToken: 't',
}
const second: Me = {
  ...me,
  userId: 'u2',
  workspaceId: 'w2',
  workspaceName: 'Second',
  role: 'accounts-executive',
}

function open(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/join" element={<JoinPage />} />
          <Route path="/workspaces" element={<WorkspacesPage />} />
          <Route path="/cases" element={<AppShell pages={[]}>the cases</AppShell>} />
        </Routes>
      </SessionProvider>
    </MemoryRouter>,
  )
}
const signedOut = { 'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no') }
const body = (call?: { init: RequestInit }) => JSON.parse(String(call?.init.body))

describe('the first page after signing in', () => {
  it('is a choice only when there is one', () => {
    expect(firstPage({ ...me, workspaces: [FIRST] })).toBe('/cases')
    expect(firstPage(me)).toBe('/workspaces')
    expect(firstPage({ ...me, workspaces: [FIRST], invitations: [INVITATION] })).toBe('/workspaces')
  })

  it('names each workspace with the role in it, and goes into the one chosen', async () => {
    const { calls } = mockApi({
      ...signedOut,
      'POST /v1/auth/login': () => jsonResponse(me),
      'POST /v1/workspaces/switch': () => jsonResponse(second),
    })
    open('/login')
    await userEvent.type(screen.getByTestId('login-email'), 'asha@a.test')
    await userEvent.type(screen.getByTestId('login-password'), 'a long password')
    await userEvent.click(screen.getByTestId('login-submit'))
    const rows = await screen.findAllByTestId('workspace')
    expect(rows.map((r) => r.textContent)).toEqual([
      expect.stringContaining('FirstOwner'),
      expect.stringContaining('SecondAccounts executive'),
    ])
    await userEvent.click(rows[1])
    expect(await screen.findByText('the cases')).toBeInTheDocument()
    expect(body(calls.at(-1))).toEqual({ workspaceId: 'w2' })
    expect(screen.getByTestId('workspace-menu')).toHaveTextContent('SecondAccounts executive')
  })
})

describe('changing workspace', () => {
  it('switches from the menu, and shows a refusal without leaving', async () => {
    let answer = () => errorResponse(404, 'not_found', 'The workspace was not found.')
    mockApi({ 'GET /v1/me': () => jsonResponse(me), 'POST /v1/workspaces/switch': () => answer() })
    open('/cases')
    const goToSecond = async () => {
      await userEvent.click(await screen.findByTestId('workspace-menu'))
      await userEvent.click(await screen.findByRole('menuitem', { name: /Second/ }))
    }
    await goToSecond()
    expect(await screen.findByTestId('error-message')).toHaveTextContent('could not find')
    expect(screen.getByTestId('workspace-menu')).toHaveTextContent('First')
    answer = () => jsonResponse(second)
    await waitFor(() => expect(screen.queryByRole('menu')).toBeNull())
    await goToSecond()
    await waitFor(() => expect(screen.getByTestId('workspace-menu')).toHaveTextContent('Second'))
  })

  it('takes an invitation and creates another workspace', async () => {
    const { calls } = mockApi({
      'GET /v1/me': () => jsonResponse({ ...me, invitations: [INVITATION] }),
      'POST /v1/workspaces/join': () => errorResponse(422, 'validation_failed', 'It has expired.'),
      'POST /v1/workspaces': () => jsonResponse({ ...me, workspaceName: 'Fourth' }, 201),
    })
    open('/workspaces')
    await waitFor(() => expect(screen.getByTestId('invitation')).toHaveTextContent('Third'))
    await userEvent.click(screen.getByTestId('invitation'))
    expect(await screen.findByTestId('error-message')).toHaveTextContent('expired')
    expect(body(calls.at(-1))).toEqual({ inviteId: 'i3' })
    await userEvent.click(screen.getByTestId('workspace-new'))
    await userEvent.type(screen.getByTestId('workspace-name'), 'Fourth')
    await userEvent.click(screen.getByTestId('workspace-create'))
    expect(await screen.findByTestId('workspace-menu')).toHaveTextContent('Fourth')
    expect(body(calls.at(-1))).toEqual({ name: 'Fourth' })
  })
})

describe('the invitation link', () => {
  const invite = {
    inviteId: 'i3',
    email: 'asha@a.test',
    workspaceName: 'Third',
    role: 'accounts-executive',
  }
  const preview = (hasAccount: boolean) => ({
    'POST /v1/invites/preview': () => jsonResponse({ ...invite, hasAccount }),
  })

  it('asks a new person for a password', async () => {
    const { calls } = mockApi({
      ...signedOut,
      ...preview(false),
      'POST /v1/invites/accept': () => jsonResponse({ email: 'asha@a.test' }),
    })
    open('/join?token=abc')
    expect(await screen.findByText('Join Third')).toBeInTheDocument()
    expect(screen.getByText(/asha@a.test is invited as Accounts executive/)).toBeInTheDocument()
    await userEvent.type(screen.getByTestId('join-password'), 'x'.repeat(12))
    await userEvent.click(screen.getByRole('button', { name: 'Join' }))
    expect(await screen.findByTestId('join-done')).toHaveTextContent(
      'Third is added to asha@a.test',
    )
    expect(body(calls.at(-1))).toEqual({ token: 'abc', password: 'x'.repeat(12) })
  })

  it('never asks someone with an account for a password', async () => {
    const { calls } = mockApi({
      ...signedOut,
      ...preview(true),
      'POST /v1/invites/accept': () => jsonResponse({ email: 'asha@a.test' }),
    })
    open('/join?token=abc')
    const form = await screen.findByTestId('join-form')
    expect(screen.queryByTestId('join-password')).toBeNull()
    await userEvent.click(within(form).getByRole('button', { name: 'Join' }))
    expect(await screen.findByTestId('join-done')).toBeInTheDocument()
    expect(body(calls.at(-1))).toEqual({ token: 'abc' })
  })

  it('goes straight in when signed in as the invited address', async () => {
    const { calls } = mockApi({
      'GET /v1/me': () => jsonResponse(me),
      ...preview(true),
      'POST /v1/workspaces/join': () => jsonResponse(second),
    })
    open('/join?token=abc')
    await userEvent.click(await screen.findByRole('button', { name: 'Join' }))
    expect(await screen.findByText('the cases')).toBeInTheDocument()
    expect(body(calls.at(-1))).toEqual({ inviteId: 'i3' })
  })

  it('says so when someone else is signed in', async () => {
    mockApi({
      'GET /v1/me': () => jsonResponse({ ...me, email: 'ravi@a.test' }),
      ...preview(true),
    })
    open('/join?token=abc')
    expect(await screen.findByText(/You are signed in as ravi@a.test/)).toBeInTheDocument()
  })

  it('says when the link cannot be used', async () => {
    mockApi({
      ...signedOut,
      'POST /v1/invites/preview': () => errorResponse(422, 'validation_failed', 'It has expired.'),
    })
    open('/join?token=abc')
    expect(await screen.findByRole('alert')).toHaveTextContent('It has expired.')
  })
})
