import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { SessionProvider } from '../api/session'
import { errorResponse, jsonResponse, mockApi } from '../test/mockApi'
// Loaded here, so that the first test does not spend its time on opening every page.
import './appPages'
import './pages'
import { registerRoute, routeRegistry } from './registry'

afterEach(() => vi.unstubAllGlobals())

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <App />
      </SessionProvider>
    </MemoryRouter>,
  )
}

const ME = {
  userId: 'u1',
  email: 'owner@acme.test',
  role: 'owner',
  workspaceId: 'w1',
  aiProcessingEnabled: false,
  csrfToken: 'csrf',
}

describe('route registry', () => {
  it('has one entry per page of the shell', () => {
    expect(routeRegistry.map((r) => r.path)).toEqual([
      '/',
      '/signup',
      '/verify',
      '/join',
      '/reset',
      '/login',
      '/workspaces',
      '/overview',
      '/cases',
      '/cases/:caseId',
      '/orders',
      '/orders/:salesOrderId',
      '/stock',
      '/approvals',
      '/payments',
      '/payments/:statementId',
      '/procurement',
      '/procurement/vendors/:vendorId',
      '/procurement/:purchaseId',
      '/records',
      '/knowledge',
      '/team',
      '/settings',
      '/audit-log',
      '/connect/zoho',
    ])
  })

  it('refuses a duplicate path', () => {
    expect(() =>
      registerRoute({ path: '/login', label: 'x', protected: false, component: () => null }),
    ).toThrow(/already registered/)
  })

  it('renders the public pages', async () => {
    mockApi({ 'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no') })
    renderAt('/signup')
    expect(await screen.findByTestId('signup-form')).toBeInTheDocument()
  })

  it('sends a signed-out visitor from a protected page to sign in', async () => {
    mockApi({ 'GET /v1/me': () => errorResponse(401, 'unauthenticated', 'no') })
    renderAt('/cases')
    expect(await screen.findByTestId('login-form')).toBeInTheDocument()
  })

  it('shows the protected page and the navigation once signed in', async () => {
    mockApi({
      'GET /v1/me': () => jsonResponse(ME),
      'GET /v1/cases': () => jsonResponse({ items: [] }),
      'GET /v1/buyers': () => jsonResponse({ items: [] }),
    })
    renderAt('/cases')
    // The page's code loads on first use, which takes longer when every suite runs at once.
    expect(
      await screen.findByTestId('cases-empty', undefined, { timeout: 5000 }),
    ).toBeInTheDocument()
    expect(screen.getByTestId('nav-cases')).toBeInTheDocument()
    expect(screen.getByTestId('sign-out')).toBeInTheDocument()
  })
})
