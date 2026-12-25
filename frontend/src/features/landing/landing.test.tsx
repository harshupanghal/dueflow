import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PaperCheck } from './PaperCheck'
import { ProductPreview } from './ProductPreview'
import { CASES } from './paperCases'

/** A browser that says whether the person asked for less motion. */
function motion(reduced: boolean) {
  vi.stubGlobal('matchMedia', () => ({ matches: reduced }))
}
const pass = (ms: number) => act(() => vi.advanceTimersByTime(ms))
const pressed = () => screen.getByRole('button', { pressed: true }).textContent

beforeEach(() => vi.useFakeTimers())
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('the papers being checked', () => {
  it('goes on to the next difference by itself until it is paused', () => {
    motion(false)
    render(<PaperCheck />)
    expect(pressed()).toBe('Quantity')
    for (let i = 0; i < 10; i++) pass(1000)
    expect(pressed()).toBe('Rate')
    fireEvent.click(screen.getByRole('button', { name: 'Pause' }))
    for (let i = 0; i < 20; i++) pass(1000)
    expect(pressed()).toBe('Rate')
  })

  it('stays on what the visitor picked', () => {
    motion(false)
    render(<PaperCheck />)
    fireEvent.click(screen.getByTestId('paper-delivery'))
    for (let i = 0; i < 20; i++) pass(1000)
    expect(pressed()).toBe('Delivery')
    expect(screen.getByText(CASES[2].finding)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Play' })).toBeInTheDocument()
  })

  it('shows the answer at once and never moves for a person who asked for less motion', () => {
    motion(true)
    render(<PaperCheck />)
    expect(screen.queryByRole('button', { name: 'Pause' })).toBeNull()
    pass(60_000)
    expect(pressed()).toBe('Quantity')
    fireEvent.click(screen.getByTestId('paper-rate'))
    expect(screen.getByText(CASES[1].finding)).toBeInTheDocument()
  })

  it('waits while it is out of sight', () => {
    motion(false)
    vi.stubGlobal(
      'IntersectionObserver',
      class {
        observe() {}
        disconnect() {}
      },
    )
    render(<PaperCheck />)
    pass(60_000)
    expect(pressed()).toBe('Quantity')
  })

  it.each(CASES)('says what the papers of "$name" show', (c) => {
    // The row the check stops at really holds two different figures.
    const figures = c.papers.map((p) => p.figures[c.row]).filter((v) => v !== null)
    expect(new Set(figures).size).toBe(2)
    // And quantity times rate is the total on every paper that carries all three.
    for (const { figures: f } of c.papers) {
      if (f[2] === null || f[3] === null) continue
      expect(Number(f[1]) * Number(f[2])).toBe(Number(f[3].replaceAll(',', '')))
    }
  })
})

describe('the questions DueFlow answers', () => {
  it('changes the list with the question', () => {
    render(<ProductPreview />)
    const before = screen.getAllByTestId('sample-row').map((r) => r.textContent)
    fireEvent.click(screen.getByRole('tab', { name: 'Who still owes us?' }))
    const panel = screen.getByRole('tabpanel', { name: 'Who still owes us?' })
    const after = within(panel)
      .getAllByTestId('sample-row')
      .map((r) => r.textContent)
    expect(after).not.toEqual(before)
  })
})
