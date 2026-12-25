import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { jsonResponse, mockApi } from '../../test/mockApi'
import { AddValueForm } from './AddValueForm'

afterEach(() => vi.unstubAllGlobals())

describe('add value form', () => {
  it('enters a new line value at version 0', async () => {
    const key = 'invoice.line.L2.quantity'
    const { calls } = mockApi({ [`PUT /v1/cases/c1/values/${key}`]: () => jsonResponse({}) })
    const onDone = vi.fn()
    render(<AddValueForm caseId="c1" existing={new Set()} onDone={onDone} />)
    expect(screen.queryByTestId('add-value-text')).toBeNull()
    await userEvent.click(screen.getByTestId('add-value-open'))
    await userEvent.selectOptions(screen.getByTestId('add-value-role'), 'invoice')
    await userEvent.clear(screen.getByTestId('add-value-line'))
    await userEvent.type(screen.getByTestId('add-value-line'), 'L2')
    await userEvent.type(screen.getByTestId('add-value-text'), '40')
    await userEvent.click(screen.getByTestId('add-value-save'))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(calls[0].init.body).toBe('{"action":"enter","value":"40","valueVersion":0}')
  })

  it('does not offer to add a value that already exists', async () => {
    render(
      <AddValueForm caseId="c1" existing={new Set(['po.line.L1.quantity'])} onDone={vi.fn()} />,
    )
    await userEvent.click(screen.getByTestId('add-value-open'))
    await userEvent.type(screen.getByTestId('add-value-text'), '40')
    expect(screen.getByTestId('add-value-save')).toBeDisabled()
  })
})
