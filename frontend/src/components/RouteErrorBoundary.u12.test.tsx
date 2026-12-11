import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { MockInstance } from 'vitest'
import { RouteErrorBoundary } from './RouteErrorBoundary'

const SECRET = 'invoice INV-9 total mismatch at rules.ts:12' // pragma: allowlist secret

function Boom(): never {
  throw new Error(SECRET)
}

let consoleError: MockInstance

beforeEach(() => {
  // React itself reports a caught render error in development; it is silenced here so only what
  // the component would log is left to check.
  consoleError = vi.spyOn(console, 'error').mockImplementation(() => undefined)
})

afterEach(() => vi.restoreAllMocks())

const wrap = (child: React.ReactNode) =>
  render(
    <MemoryRouter>
      <RouteErrorBoundary>{child}</RouteErrorBoundary>
    </MemoryRouter>,
  )

describe('RouteErrorBoundary', () => {
  it('shows the fixed message and a link to the cases list', () => {
    wrap(<Boom />)
    expect(screen.getByText('Something went wrong')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Go to cases' })).toHaveAttribute('href', '/cases')
  })

  it('never shows the thrown message or a stack', () => {
    const { container } = wrap(<Boom />)
    expect(container).not.toHaveTextContent(SECRET)
    expect(container).not.toHaveTextContent('rules.ts')
  })

  it('logs nothing of its own', () => {
    const others = (['log', 'info', 'warn', 'debug'] as const).map((m) =>
      vi.spyOn(console, m).mockImplementation(() => undefined),
    )
    wrap(<Boom />)
    for (const spy of others) expect(spy).not.toHaveBeenCalled()
    // No catch hook means the only console.error output is React's own development report.
    expect(RouteErrorBoundary.prototype.componentDidCatch).toBeUndefined()
    const reports = consoleError.mock.calls.map((args) => args.map(String).join(' '))
    expect(reports.every((r) => r.includes('Uncaught') || r.includes('above error'))).toBe(true)
  })

  it('renders the children when nothing fails', () => {
    wrap(<p>All good</p>)
    expect(screen.getByText('All good')).toBeInTheDocument()
    expect(screen.queryByText('Something went wrong')).not.toBeInTheDocument()
  })
})
