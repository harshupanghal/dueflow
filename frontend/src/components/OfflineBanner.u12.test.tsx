import { act, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { OfflineBanner } from './OfflineBanner'

let online = true

beforeEach(() => {
  online = true
  vi.spyOn(navigator, 'onLine', 'get').mockImplementation(() => online)
})

afterEach(() => vi.restoreAllMocks())

function goOffline() {
  online = false
  act(() => {
    window.dispatchEvent(new Event('offline'))
  })
}

function goOnline() {
  online = true
  act(() => {
    window.dispatchEvent(new Event('online'))
  })
}

describe('OfflineBanner', () => {
  it('renders nothing while online', () => {
    const { container } = render(<OfflineBanner />)
    expect(container).toBeEmptyDOMElement()
  })

  it('shows a status banner after an offline event', () => {
    render(<OfflineBanner />)
    goOffline()
    const banner = screen.getByRole('status')
    expect(banner).toHaveTextContent('You are offline. Changes are turned off')
  })

  it('hides again after an online event', () => {
    render(<OfflineBanner />)
    goOffline()
    goOnline()
    expect(screen.queryByTestId('offline-banner')).not.toBeInTheDocument()
  })

  it('shows at once when the page starts offline', () => {
    online = false
    render(<OfflineBanner />)
    expect(screen.getByTestId('offline-banner')).toBeInTheDocument()
  })

  it('stops listening when unmounted', () => {
    const remove = vi.spyOn(window, 'removeEventListener')
    const { unmount } = render(<OfflineBanner />)
    unmount()
    const removed = remove.mock.calls.map(([type]) => type)
    expect(removed).toEqual(expect.arrayContaining(['online', 'offline']))
  })
})
