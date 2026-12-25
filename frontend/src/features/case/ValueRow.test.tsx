import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ValueRow } from './ValueRow'

describe('value row', () => {
  it('corrects, not enters, a value that was typed in by hand', async () => {
    const onSave = vi.fn()
    const item = {
      fieldKey: 'po.line.L1.quantity',
      proposedValue: null,
      currentValue: '100',
      status: 'corrected' as const,
      moneyAffecting: true,
      confidence: null,
      valueVersion: 1,
    }
    render(<ValueRow item={item} canEdit busy={false} onSave={onSave} />)
    expect(screen.queryByTestId(`value-input-${item.fieldKey}`)).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: /Correct/ }))
    await userEvent.type(screen.getByTestId(`value-input-${item.fieldKey}`), '90')
    await userEvent.click(screen.getByTestId(`value-save-${item.fieldKey}`))
    expect(onSave).toHaveBeenCalledWith(item, 'correct', '90')
  })
})
