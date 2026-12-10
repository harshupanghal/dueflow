import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { chipKinds, chips } from '../theme/tokens'
import { AppThemeProvider } from '../theme/AppThemeProvider'
import { StatusChip } from './StatusChip'

describe('StatusChip', () => {
  it.each(chipKinds)('shows the label text and a %s icon', (kind) => {
    render(
      <AppThemeProvider>
        <StatusChip kind={kind} label={`Label ${kind}`} />
      </AppThemeProvider>,
    )
    expect(screen.getByText(`Label ${kind}`)).toBeVisible()
    const icon = screen.getByTestId(`status-icon-${kind}`)
    expect(icon.tagName.toLowerCase()).toBe('svg')
    expect(icon).toHaveAttribute('aria-hidden', 'true')
  })

  it('uses a different icon shape for every kind', () => {
    render(
      <>
        {chipKinds.map((kind) => (
          <StatusChip key={kind} kind={kind} label={kind} />
        ))}
      </>,
    )
    const shapes = chipKinds.map((kind) =>
      screen.getByTestId(`status-icon-${kind}`).querySelector('path')?.getAttribute('d'),
    )
    expect(new Set(shapes).size).toBe(chipKinds.length)
  })

  it('colours the chip from the theme tokens', () => {
    render(<StatusChip kind="warning" label="Stale" />)
    const chip = screen.getByTestId('status-chip-warning')
    const style = getComputedStyle(chip)
    expect(style.backgroundColor).toBe(hexToRgb(chips.warning.background))
    expect(style.color).toBe(hexToRgb(chips.warning.text))
  })

  it('keeps the label as the accessible text, not the icon', () => {
    render(<StatusChip kind="danger" label="Unresolved" />)
    expect(screen.getByTestId('status-chip-danger')).toHaveTextContent(/^Unresolved$/)
  })
})

function hexToRgb(hex: string): string {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16))
  return `rgb(${r}, ${g}, ${b})`
}
