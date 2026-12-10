import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api/client'
import { jsonResponse, mockApi } from '../test/mockApi'
import { DataRegion } from './DataRegion'
import { ErrorMessage } from './ErrorMessage'
import { LiveRegion } from './LiveRegion'

afterEach(() => vi.unstubAllGlobals())

const STACK = 'Traceback (most recent call last):\n  File "app/case/service.py", line 42'

async function serverError() {
  mockApi({
    'GET /v1/boom': () =>
      jsonResponse(
        { error: { code: 'internal', message: STACK, details: { stack: STACK } }, trace: STACK },
        500,
      ),
  })
  return api.get('/v1/boom').catch((e: unknown) => e)
}

describe('LiveRegion', () => {
  it('is polite by default with role status', () => {
    render(<LiveRegion message="Saved" />)
    const region = screen.getByRole('status')
    expect(region).toHaveAttribute('aria-live', 'polite')
    expect(region).toHaveTextContent('Saved')
  })

  it('is assertive with role alert when asked', () => {
    render(<LiveRegion message="Failed" politeness="assertive" />)
    expect(screen.getByRole('alert')).toHaveAttribute('aria-live', 'assertive')
  })

  it('stays rendered when empty and shows a changed message', () => {
    const { rerender } = render(<LiveRegion message="" />)
    expect(screen.getByRole('status')).toBeEmptyDOMElement()
    rerender(<LiveRegion message="3 values confirmed" />)
    expect(screen.getByRole('status')).toHaveTextContent('3 values confirmed')
  })
})

describe('ErrorMessage', () => {
  it('shows only the plain message for a 500 whose body holds a stack trace', async () => {
    render(<ErrorMessage error={await serverError()} />)
    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('Something went wrong on our side. Try again in a moment.')
    expect(alert).not.toHaveTextContent('Traceback')
    expect(alert).not.toHaveTextContent('service.py')
  })

  it('shows the fixed fallback for an error that is not an ApiError', () => {
    render(<ErrorMessage error={new Error('TypeError: x is undefined at y.js:1')} />)
    expect(screen.getByRole('alert')).toHaveTextContent(
      'The request could not be completed. Check your connection and try again.',
    )
    expect(screen.getByRole('alert')).not.toHaveTextContent('y.js')
  })

  it('shows Retry only with onRetry, and calls it', async () => {
    const { rerender } = render(<ErrorMessage error={null} />)
    expect(screen.queryByRole('button', { name: 'Retry' })).not.toBeInTheDocument()
    const onRetry = vi.fn()
    rerender(<ErrorMessage error={null} onRetry={onRetry} />)
    await userEvent.setup().click(screen.getByRole('button', { name: 'Retry' }))
    expect(onRetry).toHaveBeenCalledTimes(1)
  })
})

describe('DataRegion', () => {
  const view = (state: Parameters<typeof DataRegion>[0]['state'], error: unknown = null) =>
    render(
      <DataRegion state={state} error={error} onRetry={() => undefined} emptyPrompt="No cases yet">
        <p>The content</p>
      </DataRegion>,
    )

  it.each(['loading', 'idle'] as const)('shows busy skeleton rows while %s', (state) => {
    view(state)
    const region = screen.getByRole('status')
    expect(region).toHaveAttribute('aria-busy', 'true')
    expect(region.querySelectorAll('.MuiSkeleton-root').length).toBeGreaterThan(0)
    expect(screen.queryByText('The content')).not.toBeInTheDocument()
  })

  it('shows the empty prompt when empty', () => {
    view('empty')
    expect(screen.getByText('No cases yet')).toBeInTheDocument()
    expect(screen.queryByText('The content')).not.toBeInTheDocument()
  })

  it('shows the error with Retry when failed', async () => {
    view('error', await serverError())
    expect(screen.getByRole('alert')).toHaveTextContent('Something went wrong on our side.')
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
    expect(screen.queryByText('The content')).not.toBeInTheDocument()
  })

  it('shows the content when ready', () => {
    view('ready')
    expect(screen.getByText('The content')).toBeInTheDocument()
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })
})
